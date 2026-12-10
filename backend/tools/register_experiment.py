"""Store an aggregated experiment JSON from git (unchanged bytes) for /api/experiments.

  python -m backend.tools.register_experiment --id final_1210_validation \
      --ref origin/release/final-20261210 --path benchmark_expand/validation/final_metrics.json \
      --title "..." --note "..."
Refuses to change an existing experiment with different content (use a new id).
"""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from backend.app import store
from backend.tools.final_track1 import safe_id

ROOT = Path(__file__).resolve().parents[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", required=True)
    ap.add_argument("--ref", required=True)
    ap.add_argument("--path", required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--note", default="")
    ap.add_argument("--doc", default="")
    a = ap.parse_args()
    safe_id(a.id)
    commit = subprocess.run(["git", "rev-parse", a.ref], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    raw = subprocess.run(["git", "show", f"{commit}:{a.path}"], cwd=ROOT, capture_output=True, check=True).stdout
    data = json.loads(raw)
    meta = {"experiment_id": a.id, "title": a.title, "kind": "aggregated_metrics", "official": False,
            "rescored_by_backend": False,
            "source": {"commit": commit, "path": a.path, "sha256": hashlib.sha256(raw).hexdigest(), "doc": a.doc},
            "sections": [k for k in data if k != "sha256"],
            "separate_from": ["/api/instances (12-scene instance evaluation)", "/api/track2 (expansion20)"],
            "note": a.note}
    d = store.STORE / "experiments" / a.id
    if (d / "meta.json").exists():
        old = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        if old["source"]["sha256"] != meta["source"]["sha256"]:
            raise SystemExit(f"{a.id} exists with different content; use a new id")
    d.mkdir(parents=True, exist_ok=True)
    (d / "metrics.json").write_bytes(raw)
    store.write_json(d / "meta.json", meta)
    print(json.dumps({"ok": True, **meta}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
