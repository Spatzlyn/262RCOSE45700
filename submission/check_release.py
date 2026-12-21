"""Offline checks for release artifacts. No inference or private media required."""
import hashlib
import json
from pathlib import Path

if not __debug__:
    raise RuntimeError("Run without -O")
root = Path(__file__).resolve().parents[1]
store = root / "backend/store/experiments/final_1210_validation"
raw = (store / "metrics.json").read_bytes()
meta = json.loads((store / "meta.json").read_bytes())
assert hashlib.sha256(raw).hexdigest() == meta["source"]["sha256"]
m = json.loads(raw)
assert m == json.loads((root / "benchmark_expand/validation/final_metrics.json").read_bytes())
p, t = m["photos"], m["transfer"]
assert (p["n"], p["held"], len(p["runs"])) == (104, 16, 6)
assert [p["runs"][k + "_revised"]["hits"] for k in "ab"] == [235, 195]
assert (t["incidents"], t["n"]) == (5, 12)
assert [t[k]["normalized_hit"] for k in ("single1", "history1")] == [4, 0]
d = json.loads((root / "benchmark_expand/diagnosis/dev_ablation.json").read_bytes())
assert [d["video"][k]["iou50"] for k in ("single", "3", "5", "history")] == [11, 2, 3, 2]
for name in ("FinalReport", "Specification", "PosterPlan"):
    assert (root / "submission" / (name + ".pdf")).read_bytes().startswith(b"%PDF")
print("Aggregate API payload, selected counts and document headers OK")
