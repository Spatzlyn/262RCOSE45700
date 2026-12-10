"""Diagnostic (not frozen) Track 1 runs are scored for display but never comparable."""
import json
import shutil

import pytest

from backend.app import store
from backend.app.instance_api import compare, evaluate
from backend.scorer.score import canonical_hash


@pytest.fixture()
def tmp_store(tmp_path, monkeypatch):
    dst = tmp_path / "store"
    shutil.copytree(store.STORE, dst, ignore=shutil.ignore_patterns("results", "cache", "frames", "videos_h264"))
    monkeypatch.setattr(store, "STORE", dst)
    return dst


def add_run(run_id, model_id, items, sha_override=None):
    manifest = {"schema_version": "1.1-review", "split_version": "t", "scope": "diagnostic", "freeze_hash": None,
                "items": [{"item_id": i, "image_sha256": items[i]["image_sha256"]} for i in items]}
    rd = store.run_dir(run_id)
    for i in items:
        store.write_json(rd / "predictions" / f"{i}.json",
                         {"item_id": i, "status": "ok", "attempt": 1, "output_text": "not json",
                          "input_sha256": sha_override or items[i]["image_sha256"]})
    store.write_json(rd / "requests.json", [{"item_id": i, "data_kind": "real"} for i in items])
    store.write_json(rd / "run.json", {"run_id": run_id, "schema_version": "1.1-review", "status": "imported",
                                       "data_kind": "real", "response_policy": "first_response", "official": False,
                                       "model": {"model_id": model_id, "revision": "r", "quantization": "nf4"},
                                       "data_version": {"scope": "diagnostic", "freeze_hash": None,
                                                        "manifest_sha256": canonical_hash(manifest)}})


def test_diagnostic_runs_are_scored_but_not_comparable(tmp_store):
    cat = store.items()
    items = {i: cat[i] for i in ("pilot_001", "pilot_002")}
    add_run("diag_a", "model-a", items)
    add_run("diag_b", "model-b", items)
    a = evaluate("diag_a")
    assert a["status"] == "partial_diagnostic" and a["comparable_test"] is False
    assert a["summary"]["n_requests"] == 2 and len(a["items"]) == 2
    assert all(i["prediction_status"] == "invalid" for i in a["items"])  # failures stay in the denominator
    c = compare("diag_a", "diag_b")
    assert c["comparable"] is False and c["score_delta"] is None
    assert any("diagnostic" in r for r in c["reasons"])
    assert c["base"]["summary"] and c["target"]["summary"]


def test_diagnostic_rejects_input_hash_mismatch(tmp_store):
    cat = store.items()
    add_run("diag_bad", "model-a", {"pilot_001": cat["pilot_001"]}, sha_override="0" * 64)
    out = evaluate("diag_bad")
    assert out["status"] == "excluded" and "mismatch" in out["reason"]
