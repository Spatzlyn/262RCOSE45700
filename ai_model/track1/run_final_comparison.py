"""Run a fixed, input-only Track 1 manifest on a local multimodal checkpoint.

CPU check-only verifies input hashes. GPU generation requires the team's existing
inference environment. Model adapters/remote-code execution and retries are disabled.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from backend.worker.worker import build_messages, load_prompt
from backend.scorer.score import canonical_hash
from backend.tools.final_track1 import safe_id

PROMPT_VERSION = "prompt_v11_a"
INSTRUCTION = ("Enumerate ALL definite R1 occupied objects, ALL R2 connection regions, "
               "and ALL R3 visible occlusion evidence regions, not just the closest one. "
               "For each P relation include every applicable ID and each instance's normalized "
               "xyxy box. For R3 mark the observed occlusion cue/blocked image region, "
               "not invented hidden geometry. Return exactly one JSON object, no code fences.")


def check_inputs(manifest, image_root):
    if set(manifest) != {"schema_version", "split_version", "scope", "freeze_hash", "items"}:
        raise ValueError("input manifest must be the allowlisted final_track1 manifest")
    if manifest["schema_version"] != "1.1-review" or manifest["scope"] not in ("dev", "test", "diagnostic"):
        raise ValueError("unknown manifest schema/scope")
    if manifest["scope"] == "test" and not manifest["freeze_hash"]:
        raise ValueError("Test requires a frozen manifest")
    root = image_root.resolve()
    checked = {}
    for row in manifest["items"]:
        if set(row) != {"item_id", "image_relpath", "image_sha256"}:
            raise ValueError("unexpected input field (GT must never be included)")
        iid = safe_id(row["item_id"])
        path = (root/row["image_relpath"]).resolve()
        if iid in checked or not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f"invalid image path or duplicate item: {iid}")
        if hashlib.sha256(path.read_bytes()).hexdigest() != row["image_sha256"]:
            raise ValueError(f"image hash mismatch: {iid}")
        checked[iid] = path
    if not checked:
        raise ValueError("empty manifest")
    return checked


def messages(iid, path, instruction=INSTRUCTION):
    out = build_messages({"prompt": {"version": PROMPT_VERSION}, "item_id": iid}, path)
    out[1]["content"][1]["text"] += "\n" + instruction
    return out


def load_model(model_dir, quantization):
    import torch
    from transformers import AutoProcessor, BitsAndBytesConfig, AutoModelForImageTextToText
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available")
    config = json.loads((model_dir/"config.json").read_text(encoding="utf-8"))
    proc = AutoProcessor.from_pretrained(model_dir, local_files_only=True, trust_remote_code=False)
    kwargs = {"dtype": torch.bfloat16, "device_map": {"": "cuda:0"}, "local_files_only": True,
              "trust_remote_code": False}
    if quantization == "nf4":
        kwargs["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                                          bnb_4bit_use_double_quant=True,
                                                          bnb_4bit_compute_dtype=torch.bfloat16)
    if config.get("model_type") == "gemma4":
        from transformers import Gemma4ForConditionalGeneration
        proc.image_seq_length = 280
        proc.image_processor.max_soft_tokens = 280
        proc.image_processor.image_seq_length = 280
        kwargs["attn_implementation"] = {"text_config": "sdpa", "vision_config": "sdpa", "audio_config": "eager"}
        model = Gemma4ForConditionalGeneration.from_pretrained(model_dir, **kwargs)
    else:
        model = AutoModelForImageTextToText.from_pretrained(model_dir, **kwargs)
    return proc, model.eval(), config


def generate(proc, model, config, iid, path, max_tokens, seed, timeout, instruction=INSTRUCTION):
    import torch
    from PIL import Image
    from transformers import set_seed
    msg = messages(iid, path, instruction)
    kwargs = {"tokenize": False, "add_generation_prompt": True}
    gemma4 = config.get("model_type") == "gemma4"
    if gemma4:
        kwargs["enable_thinking"] = False
    rendered = proc.apply_chat_template(msg, **kwargs)
    if path.name in rendered:
        raise RuntimeError("filename leaked into rendered prompt")
    with Image.open(path) as im:
        rgb = im.convert("RGB")
    extra = {"images_kwargs": {"max_soft_tokens": 280}} if gemma4 else {}
    inputs = proc(text=rendered, images=rgb, return_tensors="pt", **extra)
    inputs = {k: v.to("cuda:0", dtype=torch.bfloat16) if v.is_floating_point() else v.to("cuda:0")
              for k, v in inputs.items()}
    set_seed(seed)
    start = time.monotonic()
    with torch.inference_mode():
        out = model.generate(**inputs, max_new_tokens=max_tokens, do_sample=False, max_time=timeout)
    torch.cuda.synchronize()
    elapsed = time.monotonic()-start
    gen = out[0, inputs["input_ids"].shape[1]:].cpu()
    eos = model.generation_config.eos_token_id
    eos = eos if isinstance(eos, list) else [eos]
    ended = len(gen) > 0 and int(gen[-1]) in eos
    timed = not ended and len(gen) < max_tokens and elapsed >= timeout*.98
    return {"status": "timeout" if timed else "ok",
            "raw_text": proc.tokenizer.decode(gen, skip_special_tokens=False),
            "output_text": proc.tokenizer.decode(gen, skip_special_tokens=True),
            "generation_seconds": round(elapsed, 3), "generated_tokens": int(len(gen)),
            "rendered_prompt_sha256": hashlib.sha256(rendered.encode()).hexdigest()}


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(path)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--images-root", type=Path, required=True)
    p.add_argument("--check-only", action="store_true")
    p.add_argument("--model-dir", type=Path)
    p.add_argument("--model-id")
    p.add_argument("--revision", help="actual checkpoint revision; preserve source record")
    p.add_argument("--quantization", choices=("nf4", "bf16"), default="nf4")
    p.add_argument("--run-id")
    p.add_argument("--out", type=Path)
    p.add_argument("--max-new-tokens", type=int, default=4096)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--timeout", type=float, default=300)
    p.add_argument("--selected-choice", type=Path)
    a = p.parse_args()
    instruction = INSTRUCTION
    if a.selected_choice:
        from backend.tools.kakao_pair import selected
        instruction = selected(a.selected_choice)
    manifest = json.loads(a.manifest.read_text(encoding="utf-8"))
    checked = check_inputs(manifest, a.images_root)
    meta, _, _ = load_prompt(PROMPT_VERSION)
    if a.check_only:
        print(json.dumps({"ok": True, "n_images": len(checked), "manifest_sha256": canonical_hash(manifest),
                          "gpu_executed": False}, ensure_ascii=False))
        return
    if not all((a.model_dir, a.model_id, a.revision, a.run_id, a.out)):
        p.error("actual run requires --model-dir, --model-id, --revision, --run-id and --out")
    safe_id(a.run_id)
    if a.out.exists():
        raise FileExistsError(a.out)
    if a.max_new_tokens <= 0 or a.timeout <= 0:
        p.error("positive generation limits required")
    proc, model, config = load_model(a.model_dir, a.quantization)
    import torch, transformers
    a.out.mkdir(parents=True, exist_ok=False)
    write(a.out/"manifest.json", manifest)
    records = {x["item_id"]: x for x in manifest["items"]}
    for iid, path in checked.items():
        started = datetime.now(timezone.utc).isoformat()
        try:
            row = generate(proc, model, config, iid, path, a.max_new_tokens, a.seed, a.timeout, instruction)
        except Exception as exc:
            row = {"status": "error", "error": f"{type(exc).__name__}: {exc}", "raw_text": None, "output_text": None}
            torch.cuda.empty_cache()
        write(a.out/"predictions"/f"{iid}.json",
              {**row, "item_id": iid, "attempt": 1, "parsed": None, "input_sha256": records[iid]["image_sha256"],
               "started_at_utc": started, "finished_at_utc": datetime.now(timezone.utc).isoformat()})
        print(iid, row["status"], flush=True)
    write(a.out/"run.json", {"run_id": a.run_id, "label": f"{a.model_id} · final {manifest['scope']}",
         "schema_version": manifest["schema_version"], "response_policy": "first_response",
         "manifest_sha256": canonical_hash(manifest),
         "model": {"model_id": a.model_id, "revision": a.revision, "quantization": a.quantization,
                   "config_sha256": hashlib.sha256((a.model_dir/"config.json").read_bytes()).hexdigest(),
                   "adapter": None, "model_type": config.get("model_type")},
         "prompt": {"version": PROMPT_VERSION, "system_sha256": meta["system_sha256"],
                    "task_sha256": meta["task_sha256"], "instance_instruction_sha256": hashlib.sha256(instruction.encode()).hexdigest()},
         "decoding": {"max_new_tokens": a.max_new_tokens, "seed": a.seed, "do_sample": False, "timeout_s": a.timeout},
         "environment": {"torch": torch.__version__, "transformers": transformers.__version__,
                         "gpu": torch.cuda.get_device_name(0)}})


if __name__ == "__main__":
    main()
