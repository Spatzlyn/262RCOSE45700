"""Read-only preflight of stored Track 1/2 runs and candidate-data readiness.

No reference mutation, no model training, no inference, no GT promotion.
The Track 2 candidate-box diagnostic is a different input condition, not an
official localization score. All source images and labels remain local.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean

from backend.app import store, track2_store as t2
from backend.scorer import track2
from backend.tools import export_v11_scoring as v11


def readrows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def csv_out(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        writer.writeheader()
        writer.writerows(rows)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def score_t1():
    fields = list(v11.FIELDS)
    rows, runs = [], []
    for rid in ["v11_a_e18f74ffcc", "v11_b_9895a83702", "v11_a_rev6_pilot6"]:
        meta = store.run_meta(rid)
        refs = store.references(store.run_version(meta))
        for mode, diag in (("first_response", False), ("fence_stripped_diagnostic", True)):
            result = v11.score(rid, diag)
            rr = v11.rows_for(rid, mode, result, meta, refs)
            rows.extend(rr)
            runs.append({
                "run_id": rid, "mode": mode, "prompt": meta["prompt"]["version"],
                "n_requests": len(rr), "valid": sum(x["prediction_status"] == "valid" for x in rr),
                "correct_fields": sum(x["fields_correct"] for x in rr),
                "reviewed_fields": sum(x["fields_scored"] for x in rr),
                "per_field": {f: {"correct": sum(x[f + "_match"] == "O" for x in rr),
                                   "n": sum(x[f + "_match"] in ("O", "X") for x in rr)} for f in fields},
            })
    return runs, rows


def t2_diagnostic(model_root):
    rid = "t2_pilot28_gemma_base"
    items, refs, preds = t2.items(), t2.references(), t2.predictions(rid)
    handoff = model_root / "ai_model/track2/판단시점_28건_예측결과_인계"
    handoff_rows = {r["item_id"]: r for r in readrows(handoff / "predictions.jsonl")}
    rows = []
    for req in t2.requests(rid):
        iid = req["item_id"]
        item, ref, pred = items[iid], refs[iid], preds[iid]
        cs = item["candidates"]
        target_ids = ref["target_candidate_ids"]
        gt = ref["target_box_xyxy_px"]
        chosen = track2.parse_selection(pred["select"], [c["candidate_id"] for c in cs])
        box = track2.parse_box(pred["box"], item["width"], item["height"])
        pbox = box["bbox_xyxy_px"]
        selected = next((c for c in cs if c["candidate_id"] == chosen["target_id"]), None)
        largest = max(cs, key=lambda c:(c["bbox_xyxy_px"][2] - c["bbox_xyxy_px"][0]) *
                                   (c["bbox_xyxy_px"][3] - c["bbox_xyxy_px"][1]))
        lowest = max(cs, key=lambda c:c["bbox_xyxy_px"][3])
        w,h = item["width"],item["height"]
        direct_iou = track2.iou(pbox,gt) if pbox and gt else 0.0
        candidate_iou = track2.iou(selected["bbox_xyxy_px"],gt) if selected and gt else 0.0
        # Retain source hashes and compare with independently published JSONL.
        m = handoff_rows[iid]
        raw_ok = all(sha(handoff / "outputs" / iid / (k+"_raw.txt")) == pred[k]["sha256"] for k in ("select","box"))
        rows.append({
            "item_id": iid,"clip_id":item["clip_id"],"decision_frame_index":item["decision_frame_index"],
            "decision_time_s":item["decision_time_s"],"n_candidates":len(cs),
            "reference_status":ref["annotation_status"],"target_ids":str(target_ids),
            "selected_id":chosen["target_id"],"selection_correct":int(chosen["valid"] and chosen["target_id"] in target_ids),
            "direct_box":json.dumps(pbox),"draft_box":json.dumps(gt),
            "direct_iou":direct_iou,"candidate_assisted_iou":candidate_iou,
            "candidate_assisted_box":json.dumps(selected["bbox_xyxy_px"] if selected else None),
            "largest_correct":int(largest["candidate_id"] in target_ids),
            "largest_candidate_iou":track2.iou(largest["bbox_xyxy_px"],gt),
            "lowest_correct":int(lowest["candidate_id"] in target_ids),
            "lowest_candidate_iou":track2.iou(lowest["bbox_xyxy_px"],gt),
            "random_expected":len(set(target_ids)&{c["candidate_id"] for c in cs})/len(cs),
            "random_candidate_expected_iou":mean(track2.iou(c["bbox_xyxy_px"],gt) for c in cs),
            "norm_xyxy_iou":track2.iou([pbox[0]*w/1000,pbox[1]*h/1000,pbox[2]*w/1000,pbox[3]*h/1000],gt),
            "norm_yxyx_iou":track2.iou([pbox[1]*w/1000,pbox[0]*h/1000,pbox[3]*w/1000,pbox[2]*h/1000],gt),
            "selected_direct_overlap":track2.iou(selected["bbox_xyxy_px"],pbox) if selected else 0.0,
            "rounded_time_can_drop_frame":int(item["decision_frame_index"]/item["fps"]-item["decision_time_s"]>1e-7),
            "handoff_hashes_match":raw_ok,
            "handoff_values_match":pbox==m["bbox_xyxy"] and chosen["target_id"]==m["target_id"],
        })
    def summary(rr):
        return {"n":len(rr),
            "selection":sum(r["selection_correct"] for r in rr),
            "largest":sum(r["largest_correct"] for r in rr), "lowest":sum(r["lowest_correct"] for r in rr),
            "random_expected":mean(r["random_expected"] for r in rr),
            **{f: {"miou":mean(r[f] for r in rr),"acc50":sum(r[f]>=.5 for r in rr)}
               for f in ("direct_iou","candidate_assisted_iou","largest_candidate_iou","lowest_candidate_iou",
                         "norm_xyxy_iou","norm_yxyx_iou")},
            "random_candidate_expected_miou":mean(r["random_candidate_expected_iou"] for r in rr),
        }
    groups = sorted({r["clip_id"] for r in rows})
    return {
        "diagnostic_only":True,"reference":"Draft isObjectA, event time ignored",
        "response_policy":t2.run_meta(rid)["response_policy"],
        "official_eligible":t2.score(rid,write=False)["summary"]["n_eligible"],
        "n_raw_hashes_verified":2*sum(r["handoff_hashes_match"] for r in rows),
        "n_prediction_rows_verified":sum(r["handoff_values_match"] for r in rows),
        "n_rounded_time_risk":sum(r["rounded_time_can_drop_frame"] for r in rows),
        "n_selection_and_direct_box_overlap":sum(r["selected_direct_overlap"]>0 for r in rows),
        "overall":summary(rows), "multi_candidate":summary([r for r in rows if r["n_candidates"]>1]),
        "by_clip":{g:summary([r for r in rows if r["clip_id"]==g]) for g in groups}
    }, rows


def data_readiness(image_root,data_root,split_version="v11-pilot-dev-20261203"):
    rows=[]
    items={k:v for k,v in store.items().items() if v["data_kind"]=="real"}
    refs=store.references("1.1-review")
    additional=readrows(data_root/"data_handoff/pilot3/pilot3_annotations.jsonl")
    drafts={r["image_sha256"]:r for r in additional}
    split=store.split(split_version)["assignments"]
    for key,it in items.items():
        r=refs.get(key) or drafts.get(it["image_sha256"])
        r=r or {}
        image=image_root/it["image_file"]
        if not image.is_file(): image=image_root/it["image_relpath"]
        rows.append({"item_id":key,"image_file":it["image_file"],"source_group":it["source_group_id"],
                     "image_hash_verified":image.is_file() and sha(image)==it["image_sha256"],
                     "split":split.get(key,"unassigned"),"review_status":r.get("annotation_status","Missing"),
                     "reviewed_fields":len(r.get("reviewed_fields",[])),
                     "objects_reviewed":bool(r.get("objects_reviewed")),
                     "evidence_reviewed_fields":len(r.get("evidence_reviewed_fields",[])),
                     "actions_reviewed":bool(r.get("actions_reviewed")),
                     "previous_pilot_or_review":key.startswith(("pilot_","candidate_")) or it["image_sha256"] in drafts,
                     "training_ready":False,
                     "reason":"Pilot/Dev exposure; incomplete full-schema GT" if r else "No reviewed GT; group split required"})
    return rows


def source_geometry(items,labels_root):
    paths = {p.name:p for p in labels_root.rglob("*.png.json")}
    result=[]
    for it in items:
        source=paths.get(it["image_file"]+".json")
        if source is None:
            continue
        lab=json.loads(source.read_text(encoding="utf-8"))
        if lab["png_filename"]!=it["image_file"]:
            raise ValueError("label/image mismatch")
        img=lab["images"][0]
        w,h=img["width"],img["height"]
        cats={c["id"]:c["name"] for c in lab["category"]}
        objects=[]
        for a in lab["annotations"]:
            # Preserve component/ring structure instead of filling holes or
            # silently replacing the original outline with its box.
            rings=a["segmentation"]["coord"]["points"]
            normalized=[[[[p["x"]/w,p["y"]/h] for p in ring] for ring in component] for component in rings]
            valid=all(len(ring)>=3 and all(0<=p[0]<=1 and 0<=p[1]<=1 for p in ring)
                      for component in normalized for ring in component)
            objects.append({"source_object_id":str(a["id"]),"source_class":cats.get(a["category_id"]),
                            "polygon_components_xy_norm":normalized,"geometry_bounds_valid":valid})
        result.append({"item_id":it["item_id"],"image_file":it["image_file"],"image_size":[w,h],
                       "source_label_sha256":sha(source),"source_geometry_status":"unreviewed_original",
                       "objects":objects})
    return result


def review_template():
    groups=collections.defaultdict(list)
    for it in t2.items().values():
        groups[it["clip_id"]].append(it)
    return [{"clip_id":key,"reference_version":"t2-reviewed-TO_FILL","reviewers":[],
             "event_frame":None,"event_time_status":"Missing","targets_confirmed":False,
             "horizon_s":2.0,"exclude_items":[],"target_overrides":{}}
            for key in sorted(groups)]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--model-root",required=True,type=Path)
    p.add_argument("--data-root",required=True,type=Path)
    p.add_argument("--images-root",required=True,type=Path)
    p.add_argument("--labels-root",required=True,type=Path)
    p.add_argument("--split-version",default="v11-pilot-dev-20261203",help="Current split; report outputs retain their historical versions")
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    t1,rows=score_t1()
    save(a.out/"track1_recheck.json",t1)
    csv_out(a.out/"track1_items.csv",rows)
    t2res,t2rows=t2_diagnostic(a.model_root)
    save(a.out/"track2_diagnostic.json",t2res)
    csv_out(a.out/"track2_items.csv",t2rows)
    data=data_readiness(a.images_root,a.data_root,a.split_version)
    csv_out(a.out/"track1_data_readiness.csv",data)
    geo=source_geometry(data,a.labels_root)
    (a.out/"source_polygon_index.jsonl").write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in geo),encoding="utf-8")
    (a.out/"track2_clip_review_TEMPLATE.jsonl").write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in review_template()),encoding="utf-8")
    summary={
        "track1_real_items":len(data), "verified_image_hashes":sum(x["image_hash_verified"] for x in data),
        "source_groups":len({x["source_group"] for x in data}),
        "reviewed":sum(x["review_status"]=="Reviewed" for x in data),
        "dev":sum(x["split"]=="dev" for x in data),
        "test":sum(x["split"]=="test" for x in data),
        "train":sum(x["split"]=="train" for x in data),
        "source_polygon_images":len(geo),
        "source_polygon_objects":sum(len(x["objects"]) for x in geo),
        "source_polygon_valid_bounds":sum(o["geometry_bounds_valid"] for x in geo for o in x["objects"]),
        "source_polygon_human_reviewed":0,
        "track2_handoff_hashes":t2res["n_raw_hashes_verified"],
        "track2_official_eligible":t2res["official_eligible"],
        "gpu_inference_performed":False,
        "training_started":False,
    }
    save(a.out/"readiness_summary.json",summary)
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
