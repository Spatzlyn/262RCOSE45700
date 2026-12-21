"""Additive relation-instance benchmark. Does not redefine historical v1.1 scores."""
from __future__ import annotations

import math
from collections import Counter

from ..score import check_format, load_schema, match_boxes
from .contract import CORE, VERSION

METRIC_VERSION = "1.2-instance-box-20261206"
IOU_THRESHOLD = 0.5
REGION_TYPES = {"R2": {"connection"}, "R3": {"occluded_forward", "occluded_lateral"}}


def valid_box(box):
    return (isinstance(box, list) and len(box) == 4
            and all(type(x) in (int, float) and math.isfinite(x) and 0 <= x <= 1 for x in box)
            and box[0] < box[2] and box[1] < box[3])


def _entries(track, relation):
    row = (track.get("relations") or {}).get(relation) or {}
    # A and U are not definite positive detections.
    if row.get("state") != "P":
        return [], []
    key = "object_id" if relation == "R1" else "region_id"
    bucket = "objects" if relation == "R1" else "regions"
    ids = row.get(key + "s", [])
    lookup = {e[key]: e for e in track.get(bucket, [])}
    return [lookup[i] for i in ids if i in lookup], [i for i in ids if i not in lookup]


def reference_errors(ref):
    """An explicit exhaustive instance review is stronger than a positive state or one example ID."""
    fields = ref.get("instance_reviewed_fields", [])
    if not isinstance(fields, list) or len(set(fields)) != len(fields) or set(fields) - set(CORE):
        return ["instance_reviewed_fields must list distinct R1/R2/R3"]
    if not fields:
        return []
    errors = []
    if ref.get("annotation_status") != "Reviewed" or len(set(ref.get("reviewers", []))) < 2:
        errors.append("instance approval needs two recorded human reviewers")
    for relation in fields:
        row = ref.get("relations", {}).get(relation, {})
        if relation not in ref.get("reviewed_fields", []) or row.get("state") not in ("P", "A"):
            errors.append(f"{relation}: instance scoring requires a definite reviewed P/A state")
            continue
        entries, unknown = _entries(ref, relation)
        if unknown or (row["state"] == "P" and not entries):
            errors.append(f"{relation}: positive requires all declared instance IDs")
        if relation == "R1":
            eligible = {o["object_id"] for o in ref.get("objects", [])
                        if o.get("location") == "in_D" and o.get("semantic_role") in ("actor", "obstacle")}
            if eligible != {e["object_id"] for e in entries}:
                errors.append("R1: all verified occupied objects must be included")
        else:
            eligible = {r["region_id"] for r in ref.get("regions", []) if r.get("type") in REGION_TYPES[relation]}
            if eligible != {e["region_id"] for e in entries}:
                errors.append(f"{relation}: all verified matching regions must be included")
            if relation == "R3":
                context = ref.get("context", {})
                ids = {i for k in ("forward_occlusion", "lateral_occlusion")
                       for i in context.get(k, {}).get("region_ids", [])}
                if ids != eligible:
                    errors.append("R3: evidence must match the union of forward/lateral regions")
        for e in entries:
            if not valid_box(e.get("bbox_xyxy_norm")):
                errors.append(f"{relation}: reviewed normalized Box required for every instance")
            if relation == "R1" and (e.get("semantic_role") not in ("actor", "obstacle")
                                     or e.get("location") != "in_D"):
                errors.append("R1: must be an actor/obstacle with contact in D")
            if relation in REGION_TYPES and e.get("type") not in REGION_TYPES[relation]:
                errors.append(f"{relation}: wrong region type")
            y = e.get("proximity_anchor_y")
            if y is not None and (type(y) not in (int, float) or not math.isfinite(y) or not 0 <= y <= 1):
                errors.append(f"{relation}: invalid proximity_anchor_y")
        # Alternate evidence sets are not an exhaustive instance annotation.
        if (ref.get("accepted_evidence_sets_by_relation") or {}).get(relation):
            errors.append(f"{relation}: remove alternative evidence sets or keep instance score excluded")
    return errors


def proximity(e):
    """Reviewed image-plane contact y only. No inferred metres or hidden-object distance."""
    y = e.get("proximity_anchor_y")
    if y is None:
        return "unknown", 1.0
    if y >= .75:
        return "near", 2.0
    if y >= .5:
        return "mid", 1.5
    return "far", 1.0


def size_group(e):
    b = e.get("bbox_xyxy_norm")
    if not valid_box(b):
        return "unknown"
    area = (b[2]-b[0])*(b[3]-b[1])
    return "small" if area < .01 else "medium" if area < .05 else "large"


def category(e, rel, prediction=False):
    raw = e.get("class") if rel == "R1" else e.get("occluder_class") if rel == "R3" and not prediction else None
    if rel == "R2":
        return "connection"
    if raw == "pedestrian":
        return "pedestrian"
    if raw in {"car", "truck", "powered_two_wheeler", "bicycle", "personal_mobility"}:
        return "vehicle"
    return "other" if raw and raw != "unknown" else "unknown"


def _shape(e, key):
    return {"id": e[key], "bbox_xyxy_norm": e.get("bbox_xyxy_norm"),
            "polygon_xy_norm": e.get("polygon_xy_norm") if e.get("polygon_reviewed") is True else None,
            "type": e.get("class") or e.get("type")}


def score_item(item_id, record, ref):
    schema = load_schema(VERSION)
    fmt = check_format(item_id, record, schema)
    pred = fmt["parsed"]["track1"] if fmt["valid"] else {}
    ref = ref or {}
    state_fields = ref.get("reviewed_fields", []) if ref.get("annotation_status") == "Reviewed" else []
    approved = ref.get("instance_reviewed_fields", []) if not reference_errors(ref) else []
    rows = {}
    for rel in CORE:
        expected = ref.get("relations", {}).get(rel, {}).get("state") if rel in state_fields else None
        predicted = pred.get("relations", {}).get(rel, {}).get("state")
        row = {"state_expected": expected, "state_predicted": predicted,
               "state_match": expected == predicted if expected in ("P", "A", "U") else None,
               "status": "excluded", "reason": "instance_not_reviewed", "instances": []}
        rows[rel] = row
        if expected == "U":
            row["reason"] = "indeterminate_reference"
            continue
        if rel not in approved:
            continue
        gt, _ = _entries(ref, rel)
        pp, _ = _entries(pred, rel)
        key = "object_id" if rel == "R1" else "region_id"
        kind = "class" if rel == "R1" else "type"
        measurable = [p for p in pp if valid_box(p.get("bbox_xyxy_norm"))]
        matches = match_boxes(measurable, gt, IOU_THRESHOLD, kind_key=kind)
        gidx, pidx = {x[key]: x for x in gt}, {x[key]: x for x in pp}
        matched_g, matched_p = set(), set()
        for pair in matches["pairs"]:
            g, p = gidx[pair["reference_id"]], pidx[pair["prediction_id"]]
            matched_g.add(g[key]); matched_p.add(p[key])
            band, weight = proximity(g)
            row["instances"].append({"status": "TP", "reference": _shape(g, key),
                                     "prediction": _shape(p, key), "iou": pair["iou"],
                                     "category": category(g, rel), "proximity": band, "weight": weight,
                                     "size": size_group(g)})
        for g in gt:
            if g[key] not in matched_g:
                band, weight = proximity(g)
                row["instances"].append({"status": "FN", "reference": _shape(g, key),
                                         "prediction": None, "iou": None, "category": category(g, rel),
                                         "proximity": band, "weight": weight, "size": size_group(g)})
        for p in pp:
            if p[key] not in matched_p:
                row["instances"].append({"status": "FP", "reference": None, "prediction": _shape(p, key),
                                         "iou": None, "category": category(p, rel, prediction=True),
                                         "proximity": "unknown", "weight": 1.0, "size": size_group(p)})
        row.update(status="computed", reason=None, **counts(row["instances"]))
    strict = None
    if all(r["status"] == "computed" for r in rows.values()):
        strict = fmt["valid"] and all(r["state_match"] and r["fn"] == r["fp"] == 0 for r in rows.values())
    return {"item_id": item_id, "prediction_status": fmt["prediction_status"],
            "reference_version": ref.get("reference_version"), "relations": rows, "strict_pass": strict}


def counts(instances):
    n = Counter(x["status"] for x in instances)
    w = Counter()
    for x in instances:
        w[x["status"]] += x["weight"]
    def f2(tp, fn, fp):
        den = 5*tp+4*fn+fp
        return 5*tp/den if den else None
    return {"tp": n["TP"], "fn": n["FN"], "fp": n["FP"], "n_gt": n["TP"]+n["FN"],
            "n_pred": n["TP"]+n["FP"], "tp_weight": w["TP"], "fn_weight": w["FN"], "fp_weight": w["FP"],
            "recall": n["TP"]/(n["TP"]+n["FN"]) if n["TP"]+n["FN"] else None,
            "precision": n["TP"]/(n["TP"]+n["FP"]) if n["TP"]+n["FP"] else None,
            "f2": f2(n["TP"], n["FN"], n["FP"]), "weighted_f2": f2(w["TP"], w["FN"], w["FP"])}


def summarize(items):
    by_relation = {}
    state_count = state_correct = 0
    for rel in CORE:
        rows = [i["relations"][rel] for i in items]
        valid = [r for r in rows if r["status"] == "computed"]
        entries = [e for r in valid for e in r["instances"]]
        states = [r["state_match"] for r in rows if r["state_match"] is not None]
        state_count += len(states); state_correct += sum(states)
        entry = {**counts(entries), "n_reviewed_scenes": len(valid), "n_excluded_scenes": len(rows)-len(valid),
                 "state_n": len(states), "state_correct": sum(states), "state_accuracy": sum(states)/len(states) if states else None}
        # GT-only stratified recall avoids attributing an unlinked region prediction to an occluder.
        for key in ("category", "proximity", "size"):
            entry["by_"+key] = {}
            for name in sorted({e[key] for e in entries if e["status"] != "FP"}):
                sub = counts([e for e in entries if e[key] == name and e["status"] != "FP"])
                entry["by_"+key][name] = {k: sub[k] for k in ("tp", "fn", "n_gt", "recall")}
        by_relation[rel] = entry
    state_acc = state_correct/state_count if state_count else None
    blockers = []
    if not items or state_count != len(items)*len(CORE):
        blockers.append("incomplete_core_state_review")
    # U states are legitimate state labels; only a definite P/A requires exhaustive instances.
    if any(r["status"] != "computed" for i in items for r in i["relations"].values()
           if r["state_expected"] in ("P", "A")):
        blockers.append("incomplete_instance_review")
    if any(not r["n_gt"] for r in by_relation.values()):
        blockers.append("all_core_relations_need_positive_support")
    macro = (sum(r["weighted_f2"] for r in by_relation.values())/len(CORE)
             if not blockers else None)
    n_strict = sum(i["strict_pass"] is not None for i in items)
    return {"metric_version": METRIC_VERSION, "geometry": "normalized_box_iou",
            "n_requests": len(items), "state_correct": state_correct, "state_n": state_count,
            "state_accuracy": state_acc, "relations": by_relation, "weighted_macro_f2": macro,
            "composite_score": 100*(.5*state_acc+.5*macro) if macro is not None else None,
            "composite_blockers": blockers, "strict_pass_n": sum(i["strict_pass"] is True for i in items),
            "strict_eligible_n": n_strict}
