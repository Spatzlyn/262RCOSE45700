"""Register the 12 new Test scenes and the two model runs as a PARTIAL diagnostic (no freeze, PM decision 12/10).

  BACKEND_STORE=/data/backend-store python -m backend.tools.register_test12_partial \
      --index $F/diagnostic_image_index.json --image-root /data/aihub_71784/images \
      --run $F/model/kakao_diag_a --run $F/model/kakao_diag_b [--dry-run]

1. Adds catalog rows for the 12 items (image file hash re-checked). Never changes an existing row.
2. Copies each model run unchanged (first responses) to store/runs/<run_id> with
   data_version.scope = "diagnostic", official = false. Never overwrites a run.
References are registered separately with import_references (agreed GT polygon12-v5-consensus-20261210).
"""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

from PIL import Image

from backend.app import store
from backend.scorer.score import canonical_hash


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def conditions(name):
    parts = Path(name).stem.split("_")  # CK_B11_R03_mrh_clear_01027671_F
    return {"scenario": parts[1], "road": parts[2], "time": parts[3], "weather": parts[4],
            "source": "aihub_filename_metadata"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--index", type=Path, required=True)
    ap.add_argument("--image-root", type=Path, required=True)
    ap.add_argument("--run", type=Path, action="append", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    index = json.loads(a.index.read_text(encoding="utf-8"))
    items = store.items()
    new_rows, errors = [], []
    for iid, row in index.items():
        img = a.image_root / row["image_relpath"]
        if not img.is_file() or sha(img) != row["image_sha256"]:
            errors.append(f"{iid}: image missing or hash differs")
            continue
        with Image.open(img) as im:
            w, h = im.size
        cat = {"item_id": iid, "data_kind": "real", "image_file": img.name, "image_relpath": row["image_relpath"],
               "image_sha256": row["image_sha256"], "image_size": {"width": w, "height": h},
               "source_dataset": "aihub_71784", "conditions": conditions(img.name), "task": "track1_current_scene",
               "input_type": "single_image", "schema_versions": ["1.1-review"], "source_group_id": None,
               "split_note": "test12 partial evaluation without freeze (PM 2026-12-10)"}
        if iid in items:
            if {k: items[iid].get(k) for k in ("image_relpath", "image_sha256")} != {k: cat[k] for k in ("image_relpath", "image_sha256")}:
                errors.append(f"{iid}: existing catalog row differs")
            continue
        new_rows.append(cat)
    runs = []
    for d in a.run:
        meta = json.loads((d / "run.json").read_text(encoding="utf-8"))
        manifest = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        ids = [i["item_id"] for i in manifest["items"]]
        if meta.get("response_policy") != "first_response" or meta.get("manifest_sha256") != canonical_hash(manifest):
            errors.append(f"{d.name}: not a first-response run or manifest hash differs")
        if set(ids) != set(index):
            errors.append(f"{d.name}: run items differ from the 12 Test items")
        preds = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (d / "predictions").glob("*.json")}
        if set(preds) != set(ids) or any(preds[i].get("attempt") != 1 or preds[i].get("input_sha256") != index[i]["image_sha256"] for i in ids):
            errors.append(f"{d.name}: every item needs exactly one first-attempt record on the right image")
        run_id = meta["run_id"]
        if store.run_meta(run_id):
            errors.append(f"{run_id}: run already exists; never overwrite")
        runs.append((d, meta, manifest, ids, run_id))
    print(json.dumps({"dry_run": a.dry_run, "new_catalog_rows": len(new_rows), "runs": [r[4] for r in runs],
                      "errors": errors}, ensure_ascii=False, indent=1))
    if errors or a.dry_run:
        raise SystemExit(1 if errors else 0)
    path = store.STORE / "items.jsonl"
    with path.open("a", encoding="utf-8") as f:
        for r in new_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    for d, meta, manifest, ids, run_id in runs:
        rd = store.run_dir(run_id)
        shutil.copytree(d / "predictions", rd / "predictions")
        store.write_json(rd / "manifest.json", manifest)
        store.write_json(rd / "requests.json", [{"item_id": i, "data_kind": "real"} for i in ids])
        store.write_json(rd / "run.json", {
            **meta, "data_kind": "real", "status": "imported", "official": False,
            "label": f"{meta.get('label', run_id)} · 부분 평가(봉인 없음)",
            "split_version": manifest.get("split_version"),
            "data_version": {"scope": "diagnostic", "freeze_hash": None,
                             "manifest_sha256": meta["manifest_sha256"]},
            "reference_version": "polygon12-v5-consensus-20261210",
            "source": {"dir": str(d)}})
    print(f"added {len(new_rows)} catalog rows, registered runs {[r[4] for r in runs]}")


if __name__ == "__main__":
    main()
