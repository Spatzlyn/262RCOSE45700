"""Read-only instance evaluation endpoints, separate from historical Report API."""
from fastapi import APIRouter, HTTPException

from backend.app import store
from backend.scorer.score import canonical_hash
from backend.scorer.v11.contract import VERSION
from backend.scorer.v11.instances import METRIC_VERSION, score_item, summarize
from backend.tools.final_track1 import manifest, safe_id

router = APIRouter(prefix="/api/instances", tags=["relation instances"])


def evaluate(run_id):
    try:
        safe_id(run_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    meta = store.run_meta(run_id)
    if not meta:
        raise HTTPException(404, "unknown run")
    base = {"run_id": run_id, "model": meta.get("model"), "label": meta.get("label"),
            "metric_version": METRIC_VERSION, "scope": None, "status": "excluded",
            "reason": None, "items": [], "summary": None, "comparable_test": False}
    if (meta.get("schema_version") != VERSION or meta.get("response_policy") != "first_response"
            or meta.get("status") != "imported" or meta.get("data_kind") != "real"):
        return {**base, "reason": "new imported first-response real v1.1 run required"}
    dv = meta.get("data_version") or {}
    scope = dv.get("scope")
    ids = [q["item_id"] for q in store.requests(run_id)]
    if scope not in ("dev", "test"):
        return {**base, "reason": "scope missing"}
    try:
        expected = manifest(meta["split_version"], scope, ids if scope == "dev" else None)
        if ids != [i["item_id"] for i in expected["items"]] or canonical_hash(expected) != dv.get("manifest_sha256"):
            raise ValueError("request manifest mismatch")
    except (ValueError, KeyError, FileNotFoundError) as exc:
        return {**base, "scope": scope, "reason": f"freeze/manifest verification failed: {exc}"}
    refs = store.references(VERSION)
    pred = store.predictions(run_id)
    rows = []
    for iid in ids:
        ref = refs.get(iid) or {}
        row = score_item(iid, pred.get(iid), ref)
        row.update(image_url=f"/api/images/{iid}", driving_area=ref.get("driving_area"),
                   annotation_status=ref.get("annotation_status", "Missing"))
        rows.append(row)
    summary = summarize(rows)
    return {**base, "scope": scope, "status": "computed" if summary["composite_score"] is not None else "partial",
            "summary": summary, "items": rows, "comparable_test": scope=="test" and summary["composite_score"] is not None,
            "comparison_contract": {"manifest_sha256": dv.get("manifest_sha256"),
                                    "freeze_hash": dv.get("freeze_hash"), "prompt": meta.get("prompt"),
                                    "decoding": meta.get("decoding"),
                                    "quantization": (meta.get("model") or {}).get("quantization"),
                                    "metric_version": METRIC_VERSION}}


@router.get("/runs")
def runs():
    rows = []
    for run_id in store.run_ids():
        meta = store.run_meta(run_id)
        if meta.get("schema_version") != VERSION:
            continue
        rows.append({"run_id": run_id, "label": meta.get("label"), "model": meta.get("model"),
                     "scope": (meta.get("data_version") or {}).get("scope"),
                     "first_response_import": meta.get("response_policy") == "first_response"})
    return {"runs": rows}


@router.get("/runs/{run_id}")
def run(run_id: str):
    return evaluate(run_id)


@router.get("/compare")
def compare(base: str, target: str):
    a, b = evaluate(base), evaluate(target)
    reasons = []
    if base == target:
        reasons.append("select two different runs")
    if not a["comparable_test"] or not b["comparable_test"]:
        reasons.append("both runs require the same completed frozen Test scope")
    if a.get("comparison_contract") != b.get("comparison_contract"):
        reasons.append("manifest, reference freeze, prompt, decoding or quantization differs")
    am, bm = a.get("model") or {}, b.get("model") or {}
    if (am.get("model_id"), am.get("revision")) == (bm.get("model_id"), bm.get("revision")):
        reasons.append("same model checkpoint; not a between-model comparison")
    ok = not reasons
    return {"comparable": ok, "reasons": reasons,
            "base": a, "target": b,
            "score_delta": b["summary"]["composite_score"]-a["summary"]["composite_score"] if ok else None}
