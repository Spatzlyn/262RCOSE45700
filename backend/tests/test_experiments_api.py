"""Aggregated experiment results are served unchanged and kept apart from scored runs."""
import hashlib
import json

from fastapi.testclient import TestClient

from backend.app import store
from backend.app.main import app

c = TestClient(app)


def test_experiment_served_unchanged_with_source_hash():
    rows = c.get("/api/experiments").json()["experiments"]
    exp = next(r for r in rows if r["experiment_id"] == "final_1210_validation")
    assert exp["official"] is False and "/api/instances" in exp["separate_from"][0]
    d = c.get("/api/experiments/final_1210_validation").json()
    raw = (store.STORE / "experiments" / "final_1210_validation" / "metrics.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == d["source"]["sha256"]
    assert d["metrics"] == json.loads(raw)
    assert d["metrics"]["photos"]["n"] == 104 and set(d["metrics"]["photos"]["runs"]) >= {"a_baseline", "b_baseline"}


def test_unknown_or_bad_experiment_id():
    assert c.get("/api/experiments/nope").status_code == 404
    assert c.get("/api/experiments/..%2Fitems").status_code in (400, 404)
