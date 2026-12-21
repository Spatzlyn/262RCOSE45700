"""Batch inference for Track 2, with exact decoded-frame alignment.

Use only the candidate export (input-only), never the reference store.
The old runner and its stored outputs remain unchanged. This is a new run
protocol; do not mix its results into the old run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path

import av
from PIL import ImageDraw, ImageFont

REVISION = "4ecc2ba63bcac23ba4a767fc87025b1450f84c9c"
MODEL_ID = "google/gemma-4-E4B-it"
PROMPT_VERSION = "t2-frame-index-v2"
HORIZON = 2.0
STEP_SECONDS = 0.2


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def frames_by_index(path, decision_index, decision_seconds=None, step=STEP_SECONDS):
    """Frame index is zero-based presentation/decode order, not a rounded time."""
    if not isinstance(decision_index, int) or decision_index < 0 or step <= 0:
        raise ValueError("invalid frame index or sampling step")
    selected = []
    start = None
    next_time = 0.0
    prev = -math.inf
    found = False
    with av.open(str(path)) as clip:
        for index, frame in enumerate(clip.decode(video=0)):
            if frame.time is None:
                raise ValueError("frame timestamp required")
            if start is None:
                start = frame.time
            t = float(frame.time - start)
            if t < prev:
                raise ValueError("non-monotonic decoded timestamps")
            prev = t
            if t + 1e-7 >= next_time or index == decision_index:
                selected.append((index, t, frame.to_image().convert("RGB")))
                next_time = t + step
            if index == decision_index:
                found = True
                break
    if not found:
        raise ValueError("decision frame beyond end of clip")
    if selected[-1][0] != decision_index:
        raise AssertionError("last frame does not match decision index")
    if decision_seconds is not None and abs(selected[-1][1] - decision_seconds) > .001:
        raise ValueError("decoded timestamp differs from item metadata")
    return selected


def validate_candidates(candidates, size, ids):
    w, h = size
    seen = set()
    for c in candidates:
        i = c["candidate_id"]
        box = c["bbox_xyxy_px"]
        if type(i) is not int or i in seen:
            raise ValueError("candidate IDs must be unique integers")
        if len(box) != 4 or any(type(v) not in (int, float) or not math.isfinite(v) for v in box):
            raise ValueError("invalid candidate box")
        x1, y1, x2, y2 = box
        if not 0 <= x1 < x2 <= w or not 0 <= y1 < y2 <= h:
            raise ValueError("candidate box outside current frame")
        seen.add(i)
    if not seen or set(ids) != seen or len(ids) != len(seen):
        raise ValueError("candidate ID list mismatch")


def mark_candidates(plain, candidates):
    """Draw all neutral candidates on the actual decoded decision frame."""
    marked = plain.copy()
    draw = ImageDraw.Draw(marked)
    font_size = max(24, plain.width // 58)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", font_size)
    except OSError:
        font = ImageFont.load_default(size=font_size)
    for c in candidates:
        x1, y1, x2, y2 = c["bbox_xyxy_px"]
        draw.rectangle([x1, y1, x2, y2], outline="yellow", width=max(3, plain.width // 480))
        label = str(c["candidate_id"])
        left, top, right, bottom = font.getbbox(label)
        label_w, label_h = right - left + 12, bottom - top + 10
        tx = min(x1, plain.width - label_w)
        ty = max(0, y1 - label_h)
        draw.rectangle([tx, ty, tx + label_w, ty + label_h], fill="black")
        draw.text((tx + 6, ty + 5 - top), label, fill="yellow", font=font)
    return marked


def questions(width, height, times, ids):
    common = (
        f"앞에서부터 시간순으로 정렬된 전방 영상 프레임입니다. "
        f"프레임 시간(초): {', '.join(f'{t:.3f}' for t in times)}. "
        "마지막 이미지가 판단 시점입니다. 이후 영상은 제공되지 않습니다. "
        f"이 시점에서 앞으로 {HORIZON:.0f}초 동안 자차와 충돌할 가능성이 가장 높은 보행자를 한 명 선택하세요. "
        "관찰한 이동 방향과 접근 추세를 종합하세요. 실제 충돌 발생 여부는 단정하지 마세요."
    )
    return {
        "select": common + (
            f" 마지막 이미지에 표시된 중립 후보 번호 {ids} 중 하나만 "
            '선택해 {"target_id": 정수} 형식의 JSON 객체만 출력하세요.'
        ),
        "box": common + (
            f" 마지막 원본 이미지의 크기는 가로 {width}, 세로 {height} 픽셀입니다. "
            "원점을 왼쪽 위로 하여 x는 오른쪽, y는 아래쪽으로 증가합니다. "
            "선택한 보행자의 현재 보이는 전신을 감싸는 박스를 원본 픽셀 기준으로 "
            "왼쪽 x, 위쪽 y, 오른쪽 x, 아래쪽 y 순서로 답하세요. "
            "0~1000 정규화 좌표, yxyx 순서, 미래 위치, 도로 영역은 사용하지 마세요. "
            'JSON 객체 {"bbox_xyxy":[x1,y1,x2,y2]} 하나만 출력하세요.'
        ),
    }


def validate_raw(raw, task, ids, size):
    try:
        obj = json.loads(raw)
        if not isinstance(obj, dict):
            return False
        if task == "select":
            return set(obj) == {"target_id"} and type(obj["target_id"]) is int and obj["target_id"] in ids
        if set(obj) != {"bbox_xyxy"}:
            return False
        box = obj["bbox_xyxy"]
        if not isinstance(box, list) or len(box) != 4 or any(
            type(v) not in (float, int) or not math.isfinite(v) for v in box
        ):
            return False
        w, h = size
        x1, y1, x2, y2 = box
        return 0 <= x1 < x2 <= w and 0 <= y1 < y2 <= h
    except (ValueError, TypeError, KeyError):
        return False


def prepare_item(it, video_root, mode="original"):
    path = (video_root / it["video_relpath"]).resolve()
    if not path.is_relative_to(video_root.resolve()) or not path.is_file():
        raise ValueError("video missing or outside video root")
    seq = frames_by_index(path, it["decision_frame_index"], it["decision_time_s"])
    if mode in ("single","early-single"):
        seq = seq[-1:]
    plain = seq[-1][2]
    if "width" in it and [it["width"], it["height"]] != list(plain.size):
        raise ValueError("video and manifest resolutions differ")
    validate_candidates(it["candidates"], plain.size, it["candidate_ids"])
    marked = mark_candidates(plain, it["candidates"])
    q = questions(*plain.size, [t for _, t, _ in seq], it["candidate_ids"])
    if mode != "original":
        horizon = 4 if mode.startswith("early-") else HORIZON
        # Identical question for both arms. Actual timestamps remain in the audit record.
        common = ("전방 이미지가 시간순으로 제공됩니다. 마지막 이미지가 판단 시점입니다. "
                  f"보이는 정보로 앞으로 {horizon:.0f}초 동안 자차와 충돌할 가능성이 가장 높은 "
                  "보행자를 한 명 선택하세요. 실제 충돌 발생 여부는 단정하지 마세요.")
        q = {k: common + v.split("단정하지 마세요.", 1)[1] for k,v in q.items()}
    record = {
        "item_id": it["item_id"],
        "decision": it["decision_time_s"],
        "decision_frame_index": it["decision_frame_index"],
        "decoded_last_frame_index": seq[-1][0],
        "decoded_last_time_s": seq[-1][1],
        "frame_indices": [i for i, _, _ in seq],
        "frame_times": [t for _, t, _ in seq],
        "size": list(plain.size),
        "video_sha256": sha(path),
        "plain_rgb_sha256": hashlib.sha256(plain.tobytes()).hexdigest(),
        "marked_rgb_sha256": hashlib.sha256(marked.tobytes()).hexdigest(),
        "candidate_ids": it["candidate_ids"],
        "prompt_version": PROMPT_VERSION if mode == "original" else "paired-v1-"+mode,
        "prompt_sha256": {k: hashlib.sha256(v.encode()).hexdigest() for k, v in q.items()},
    }
    return seq, marked, q, record


def load_model(model_dir, adapter_dir=None):
    os.environ["HF_HUB_OFFLINE"] = "1"
    import torch
    from transformers import AutoProcessor, BitsAndBytesConfig, Gemma4ForConditionalGeneration
    proc = AutoProcessor.from_pretrained(model_dir, local_files_only=True)
    model = Gemma4ForConditionalGeneration.from_pretrained(
        model_dir, local_files_only=True, device_map={"": "cuda:0"},
        dtype=torch.bfloat16,
        attn_implementation={"text_config": "sdpa", "vision_config": "sdpa", "audio_config": "eager"},
        quantization_config=BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.bfloat16),
    )
    if adapter_dir:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, adapter_dir, is_trainable=False)
    return model.eval(), proc


def infer(model, proc, images, prompt_text):
    import torch
    from transformers import set_seed
    content = [{"type": "image"} for _ in images] + [{"type": "text", "text": prompt_text}]
    prompt = proc.apply_chat_template([{"role": "user", "content": content}],
        tokenize=False, add_generation_prompt=True, enable_thinking=False)
    data = proc(text=prompt, images=images, return_tensors="pt").to(model.device)
    for key, val in data.items():
        if torch.is_floating_point(val):
            data[key] = val.to(torch.bfloat16)
    set_seed(42)
    with torch.inference_mode():
        gen = model.generate(**data, max_new_tokens=128, do_sample=False)
    return proc.decode(gen[0, data.input_ids.shape[-1]:], skip_special_tokens=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidates-json", type=Path, required=True)
    p.add_argument("--video-root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--item-id", action="append", help="repeat for a fixed subset; default all")
    p.add_argument("--model-dir", type=Path)
    p.add_argument("--adapter-dir", type=Path)
    p.add_argument("--check-only", action="store_true")
    p.add_argument("--mode", choices=["original","single","history","early-single","early-history"], default="original")
    args = p.parse_args()
    mode = args.mode
    rows = json.loads(args.candidates_json.read_text(encoding="utf-8"))["items"]
    by_id = {it["item_id"]: it for it in rows}
    if len(by_id) != len(rows):
        p.error("duplicate item IDs")
    ids = args.item_id or sorted(by_id)
    if len(set(ids)) != len(ids) or any(i not in by_id or Path(i).name != i for i in ids):
        p.error("invalid item selection")
    if not args.check_only and (not args.model_dir or not args.model_dir.is_dir()):
        p.error("existing --model-dir required")
    if args.adapter_dir and not args.adapter_dir.is_dir():
        p.error("adapter directory does not exist")
    args.out.mkdir(parents=True, exist_ok=False)
    # Pre-create every requested item, so an interrupted or failed run is not
    # silently shortened by the importer.
    for i in ids:
        (args.out / i).mkdir()
    save(args.out / "requests.json", [{"item_id": i} for i in ids])
    save(args.out / "run_meta.json", {
        "model": {"model_id": MODEL_ID, "revision": REVISION, "adapter": str(args.adapter_dir) if args.adapter_dir else None},
        "prompt_version": PROMPT_VERSION if mode == "original" else "paired-v1-"+mode, "response_policy": "check_only" if args.check_only else "first_response",
        "official": not args.check_only and mode == "original", "requested_item_ids": ids,
        "candidate_manifest_sha256": sha(args.candidates_json), "seed": 42,
        "generation": {"do_sample": False, "max_new_tokens": 128},
    })
    model, proc = (None, None) if args.check_only else load_model(args.model_dir, args.adapter_dir)
    summary = []
    for i in ids:
        out = args.out / i
        try:
            seq, marked, q, record = prepare_item(by_id[i], args.video_root, mode)
            save(out / "input_record.json", record)
            save(out / "prompts.json", q)
            if args.check_only:
                summary.append({"item_id": i, "status": "input_verified"})
                continue
            plain, history = seq[-1][2], [im for _, _, im in seq[:-1]]
            for task, key in (("select", marked), ("box", plain)):
                try:
                    raw = infer(model, proc, history + [key], q[task])
                    (out / f"{task}_raw.txt").write_text(raw, encoding="utf-8")
                    save(out / f"{task}_validation.json", {"valid": validate_raw(raw, task, by_id[i]["candidate_ids"], plain.size)})
                except Exception as exc:
                    save(out / f"{task}_validation.json", {"valid": False, "error": type(exc).__name__ + ": " + str(exc)})
            summary.append({"item_id": i, "status": "attempted"})
        except Exception as exc:
            save(out / "input_error.json", {"error": type(exc).__name__ + ": " + str(exc)})
            summary.append({"item_id": i, "status": "input_error"})
    save(args.out / "input_summary.json", summary)
    return 1 if any(r["status"] == "input_error" for r in summary) else 0


if __name__ == "__main__":
    raise SystemExit(main())
