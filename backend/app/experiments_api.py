"""Read-only aggregated experiment results (PM-computed JSON, served as is, never re-scored here).

GET /api/experiments                 list: id, title, source commit/path/sha256, sections, note
GET /api/experiments/{experiment_id} meta + the stored metrics JSON unchanged

Kept apart from /api/instances (12-scene instance evaluation) and /api/track2 (expansion20):
different targets and conditions, so results must not be merged or compared across these endpoints.
Files: store/experiments/<id>/meta.json, metrics.json (written by tools/register_experiment.py).
"""
from __future__ import annotations

import hashlib
import json

from fastapi import APIRouter, HTTPException

from backend.app import store
from backend.tools.final_track1 import safe_id

router = APIRouter(prefix="/api/experiments", tags=["experiments"])


def _dir():
    return store.STORE / "experiments"


def _load(exp_id):
    try:
        safe_id(exp_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    d = _dir() / exp_id
    if not (d / "meta.json").is_file():
        raise HTTPException(404, f"unknown experiment {exp_id}")
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    raw = (d / "metrics.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != meta["source"]["sha256"]:
        raise HTTPException(500, "stored metrics file does not match its recorded sha256")
    return meta, json.loads(raw)


@router.get("")
def experiments():
    rows = []
    if _dir().is_dir():
        for d in sorted(p for p in _dir().iterdir() if (p / "meta.json").is_file()):
            meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
            rows.append({k: meta.get(k) for k in ("experiment_id", "title", "kind", "official", "source",
                                                   "sections", "note", "separate_from")})
    return {"experiments": rows}


@router.get("/{experiment_id}")
def experiment(experiment_id: str):
    meta, metrics = _load(experiment_id)
    return {**meta, "metrics": metrics}
