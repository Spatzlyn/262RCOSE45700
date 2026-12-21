"""Read-only PM audit of the final API JSON exports.

Recomputes Track 1 counts, IoU, F2, composite and strict pass from item rows.
Checks the paired-run contract and Track 2 metric denominators. Never produces
an approval, reference, prediction or fabricated result. Missing files remain pending.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

CORE = ("R1", "R2", "R3")
WEIGHT = {"near": 2.0, "mid": 1.5, "far": 1.0, "unknown": 1.0}
VERSION = "1.2-instance-box-20261206"


def close(a, b, tolerance=1e-6):
    if a is None or b is None:
        return a is b
    return isinstance(a, (int, float)) and isinstance(b, (int, float)) and math.isclose(a, b, abs_tol=tolerance)


def ratio(n, d):
    return n/d if d else None


def box_iou(a, b):
    def box(x):
        return isinstance(x, list) and len(x) == 4 and all(
            type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 1 for v in x
        ) and x[0] < x[2] and x[1] < x[3]
    if not box(a) or not box(b):
        raise ValueError("invalid normalized box")
    inter = max(0, min(a[2], b[2])-max(a[0], b[0])) * max(0, min(a[3], b[3])-max(a[1], b[1]))
    return inter/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-inter)


def audit_run(run):
    errors = []
    def check(ok, msg):
        if not ok:
            errors.append(msg)
    if not run.get("comparable_test") or run.get("scope") != "test" or not run.get("summary"):
        return {"status": "not_ready", "run_id": run.get("run_id"), "reason": run.get("reason") or "not comparable Test",
                "errors": []}
    summary = run["summary"]
    items = run.get("items", [])
    ids = [r["item_id"] for r in items]
    check(bool(ids) and len(ids) == len(set(ids)), "empty or duplicate requests")
    check(run.get("metric_version") == VERSION and summary.get("metric_version") == VERSION, "metric version")
    check(summary.get("geometry") == "normalized_box_iou", "geometry is not Box IoU")
    check(summary["n_requests"] == len(ids), "summary request denominator")
    collections = {k: [] for k in CORE}
    states = {k: [] for k in CORE}
    scenes = Counter()
    strict = []
    prediction_statuses = Counter()
    multi_rows = []
    for item in items:
        iid = item["item_id"]
        prediction_statuses[item["prediction_status"]] += 1
        row_strict = []
        for rel in CORE:
            row = item["relations"][rel]
            expected = row.get("state_expected")
            predicted = row.get("state_predicted")
            expected_match = expected == predicted if expected in ("P", "A", "U") else None
            check(row.get("state_match") is expected_match, f"{iid} {rel}: state match")
            check(expected_match is not None, f"{iid} {rel}: state not reviewed")
            states[rel].append(expected_match)
            if expected == "U":
                check(row["status"] != "computed" and not row["instances"], f"{iid} {rel}: U instances")
                row_strict.append(None)
                continue
            check(row["status"] == "computed", f"{iid} {rel}: definite state not exhaustively reviewed")
            if row["status"] != "computed":
                row_strict.append(None)
                continue
            entries = row["instances"]
            counts = Counter(x["status"] for x in entries)
            seen_ref, seen_pred = set(), set()
            for x in entries:
                status = x["status"]
                a, b = x.get("reference"), x.get("prediction")
                check(status in ("TP", "FN", "FP"), f"{iid} {rel}: unknown instance status")
                check((a is not None) == (status in ("TP", "FN")) and
                      (b is not None) == (status in ("TP", "FP")), f"{iid} {rel}: instance endpoints")
                if a:
                    check(a["id"] not in seen_ref, f"{iid} {rel}: reused GT ID")
                    seen_ref.add(a["id"])
                if b:
                    check(b["id"] not in seen_pred, f"{iid} {rel}: reused prediction ID")
                    seen_pred.add(b["id"])
                check(close(x["weight"], 1.0 if status == "FP" else WEIGHT.get(x["proximity"])),
                      f"{iid} {rel}: contact weight")
                if status == "TP" and a and b:
                    check(a["type"] == b["type"], f"{iid} {rel}: matched type")
                    check(close(x["iou"], box_iou(a["bbox_xyxy_norm"], b["bbox_xyxy_norm"]), 2e-6)
                          and x["iou"] >= .5, f"{iid} {rel}: matched Box IoU")
            check([row["tp"], row["fn"], row["fp"]] == [counts[k] for k in ("TP", "FN", "FP")],
                  f"{iid} {rel}: row counts")
            check((expected == "P" and counts["TP"]+counts["FN"] > 0) or
                  (expected == "A" and counts["TP"]+counts["FN"] == 0), f"{iid} {rel}: GT support")
            if item["prediction_status"] != "valid":
                check(counts["TP"] == 0 and counts["FP"] == 0, f"{iid} {rel}: invalid output credited")
            row_strict.append(bool(expected_match and counts["FN"] == 0 and counts["FP"] == 0))
            scenes[rel] += 1
            collections[rel].extend(entries)
            if row["n_gt"] > 1:
                multi_rows.append({"relation": rel, "n_gt": row["n_gt"], "tp": row["tp"], "fn": row["fn"], "fp": row["fp"]})
        s = None if any(x is None for x in row_strict) else item["prediction_status"] == "valid" and all(row_strict)
        check(item["strict_pass"] is s, f"{iid}: strict pass")
        strict.append(s)
    agg = {}
    for rel in CORE:
        entries = collections[rel]
        c = Counter(x["status"] for x in entries)
        w = Counter()
        for x in entries:
            w[x["status"]] += x["weight"]
        tp, fn, fp = (c[k] for k in ("TP", "FN", "FP"))
        wt, wf, wp = (w[k] for k in ("TP", "FN", "FP"))
        fields = {"tp": tp, "fn": fn, "fp": fp, "n_gt": tp+fn, "n_pred": tp+fp,
                  "tp_weight": wt, "fn_weight": wf, "fp_weight": wp,
                  "recall": ratio(tp, tp+fn), "precision": ratio(tp, tp+fp),
                  "f2": ratio(5*tp, 5*tp+4*fn+fp), "weighted_f2": ratio(5*wt, 5*wt+4*wf+wp),
                  "state_n": sum(x is not None for x in states[rel]),
                  "state_correct": sum(x is True for x in states[rel]),
                  "n_reviewed_scenes": scenes[rel], "n_excluded_scenes": len(ids)-scenes[rel]}
        fields["state_accuracy"] = ratio(fields["state_correct"], fields["state_n"])
        claimed = summary["relations"][rel]
        for key, val in fields.items():
            check(close(claimed.get(key), val), f"{rel}: aggregate {key}")
        for group in ("category", "proximity", "size"):
            sub = {}
            for key in sorted({x[group] for x in entries if x["status"] != "FP"}):
                hit = sum(x[group]==key and x["status"]=="TP" for x in entries)
                missed = sum(x[group]==key and x["status"]=="FN" for x in entries)
                sub[key] = {"tp":hit, "fn":missed, "n_gt":hit+missed, "recall":ratio(hit,hit+missed)}
            given = claimed.get("by_"+group, {})
            check(set(given)==set(sub) and all(close(given[k].get(f),v) for k, row in sub.items() for f,v in row.items()),
                  f"{rel}: {group} strata")
            fields["by_"+group] = sub
        agg[rel] = fields
    state_n = sum(r["state_n"] for r in agg.values())
    state_correct = sum(r["state_correct"] for r in agg.values())
    state_acc = ratio(state_correct, state_n)
    macro = sum(r["weighted_f2"] for r in agg.values())/3 if all(r["n_gt"] > 0 for r in agg.values()) else None
    composite = 100*(.5*state_acc+.5*macro) if macro is not None and state_acc is not None else None
    check(not summary.get("composite_blockers"), "composite blockers remain")
    check(macro is not None and state_n == 3*len(ids), "support and state completeness")
    for k, v in {"state_n":state_n, "state_correct":state_correct, "state_accuracy":state_acc,
                 "weighted_macro_f2":macro, "composite_score":composite,
                 "strict_eligible_n":sum(x is not None for x in strict),
                 "strict_pass_n":sum(x is True for x in strict)}.items():
        check(close(summary.get(k), v), f"summary {k}")
    return {"status": "verified" if not errors else "mismatch", "run_id":run["run_id"], "model":run.get("model"),
            "n_requests":len(ids), "state_correct":state_correct, "state_n":state_n, "state_accuracy":state_acc,
            "weighted_macro_f2":macro, "composite_score":composite, "strict_pass_n":sum(x is True for x in strict),
            "strict_eligible_n":sum(x is not None for x in strict), "prediction_statuses":dict(prediction_statuses),
            "relations":agg, "multi_relation_examples":multi_rows[:3], "errors":errors}


def audit_comparison(data):
    if not data.get("comparable"):
        return {"status":"not_ready","reason":data.get("reasons",[])}
    try:
        a,b=data["base"],data["target"]
        x,y=audit_run(a),audit_run(b)
        ca,cb=a.get("comparison_contract"),b.get("comparison_contract")
        model_a,model_b=a.get("model") or {},b.get("model") or {}
        aid=[r["item_id"] for r in a.get("items",[])]
        bid=[r["item_id"] for r in b.get("items",[])]
        def gt(row):
            return sorted((e["reference"]["id"], e["reference"]["bbox_xyxy_norm"], e["reference"]["type"],
                           e["proximity"], e["weight"]) for e in row["instances"] if e["reference"])
        same_gt=all(
            ax["relations"][k]["state_expected"] == bx["relations"][k]["state_expected"] and
            gt(ax["relations"][k]) == gt(bx["relations"][k])
            for ax,bx in zip(a["items"],b["items"]) for k in CORE)
        errors=[]
        if not ca or ca != cb or not all(ca.get(k) for k in ("freeze_hash", "manifest_sha256", "prompt", "decoding", "quantization")):
            errors.append("comparison contract mismatch")
        if not aid or aid!=bid or not same_gt:
            errors.append("different request order or GT")
        if (a["run_id"]==b["run_id"] or not all(m.get("model_id") and m.get("revision") for m in (model_a,model_b))
            or (model_a.get("model_id"),model_a.get("revision")) == (model_b.get("model_id"),model_b.get("revision"))):
            errors.append("two distinct checkpoints required")
        if x["status"]!="verified" or y["status"]!="verified":
            errors.append("run-level audit did not pass")
        delta = y.get("composite_score",0)-x.get("composite_score",0) if x.get("composite_score") is not None and y.get("composite_score") is not None else None
        if not close(delta,data.get("score_delta")):
            errors.append("score_delta mismatch")
        return {"status":"verified" if not errors else "mismatch","base":x,"target":y,"score_delta":delta,
                "manifest_sha256":ca.get("manifest_sha256") if ca else None,"freeze_hash":ca.get("freeze_hash") if ca else None,
                "errors":errors}
    except (KeyError, TypeError, ValueError, ArithmeticError) as exc:
        return {"status":"mismatch","errors":[str(exc)]}


def audit_track2(report):
    try:
        n, eligible = int(report["n_requests"]), int(report["n_eligible"])
        run=report["run"]
        errors=[]
        if not 0<=eligible<=n or n!=28:
            errors.append("unexpected requests/eligible count (planned 28)")
        if sum(report.get("excluded", {}).values()) != n-eligible:
            errors.append("excluded reason counts disagree with denominator")
        if sum(report.get("labels", {}).values()) != n:
            errors.append("label counts disagree with request count")
        official = run.get("official") is True and run.get("data_kind")=="real" and run.get("response_policy")=="first_response"
        metrics={}
        for k in ("target_acc","miou","acc50"):
            m=report["overall"][k]
            if m["n"]!=eligible or not close(m["value"],ratio(m.get("numerator",0),eligible),2e-6) or (m["value"] is not None and not 0<=m["value"]<=1):
                errors.append(f"{k}: denominator or numerator")
            metrics[k]={"value":m["value"],"n":m["n"],"numerator":m.get("numerator")}
        for k,m in report["overall"].get("baselines",{}).items():
            if not 0<=m["n"]<=eligible or not close(m["value"],ratio(m.get("numerator",0),m["n"]),2e-6):
                errors.append(f"{k}: baseline denominator or numerator")
            metrics["baseline_"+k]={"value":m["value"],"n":m["n"],"numerator":m.get("numerator")}
        return {"status":"mismatch" if errors else "verified" if official and eligible else "not_ready",
                "run_id":report["run_id"],"n_requests":n,"n_eligible":eligible,"official_run_gate":official,
                "metrics":metrics,"excluded":report.get("excluded_reasons",report.get("excluded",{})),
                "scope":"four historical collision clips, Dev diagnostic","errors":errors}
    except (KeyError,TypeError,ValueError,ArithmeticError) as exc:
        return {"status":"mismatch","errors":[str(exc)]}


def load_audit(path, fn):
    if not path or not path.is_file():
        return {"status":"not_ready","reason":"result file not delivered"}
    try:
        data=path.read_bytes()
        return {**fn(json.loads(data)), "input_sha256":hashlib.sha256(data).hexdigest()}
    except (ValueError,OSError) as exc:
        return {"status":"mismatch","errors":[str(exc)]}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--comparison",type=Path)
    p.add_argument("--track2-report",type=Path)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    result={"track1":load_audit(args.comparison,audit_comparison),"track2":load_audit(args.track2_report,audit_track2),
            "notes":"Arithmetic/provenance audit only; human GT approval, media/visual QA and release approval remain separate."}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open("x",encoding="utf-8") as f:
        json.dump(result,f,ensure_ascii=False,indent=2)
        f.write("\n")
    print(json.dumps({k:v["status"] for k,v in result.items() if isinstance(v,dict)},ensure_ascii=False))
    return 1 if any(v.get("status")=="mismatch" for v in result.values() if isinstance(v,dict)) else 0


if __name__=="__main__":
    raise SystemExit(main())
