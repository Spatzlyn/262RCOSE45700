"""Compare two private independent answers and validate explicitly approved consensus references."""
import argparse
import json
import math
from pathlib import Path

from backend.scorer.score import match_boxes
from backend.scorer.v11.contract import CORE
from backend.scorer.v11.reference import check_reference
from backend.tools.final_track1 import jsonl, unique, safe_id


def simple_polygon(points):
    """Normalized simple polygon; reject repeated vertices, zero area and crossings."""
    if (not isinstance(points, list) or len(points) < 3 or any(
            not isinstance(p, list) or len(p) != 2 or any(type(x) not in (int,float)
              or not math.isfinite(x) or not 0<=x<=1 for x in p) for p in points)):
        return False
    if len({tuple(p) for p in points}) != len(points):
        return False
    n=len(points)
    def cross(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    def on(a,b,p):
        return abs(cross(a,b,p))<1e-10 and all(min(x,y)-1e-10<=z<=max(x,y)+1e-10 for x,y,z in zip(a,b,p))
    def intersects(a,b,c,d):
        return (cross(a,b,c)*cross(a,b,d)<0 and cross(c,d,a)*cross(c,d,b)<0
                or on(a,b,c) or on(a,b,d) or on(c,d,a) or on(c,d,b))
    for i in range(n):
        for j in range(i+1,n):
            if j==i+1 or (i==0 and j==n-1):
                continue
            if intersects(points[i],points[(i+1)%n],points[j],points[(j+1)%n]):
                return False
    area=sum(p[0]*points[(i+1)%n][1]-p[1]*points[(i+1)%n][0] for i,p in enumerate(points))
    return abs(area)>1e-10


def pair(a, b):
    x, y = unique(jsonl(a), "item_id"), unique(jsonl(b), "item_id")
    if set(x)!=set(y) or not x:
        raise ValueError("reviewers must cover the same nonempty item list")
    for iid in x:
        if (x[iid]["image_sha256"] != y[iid]["image_sha256"] or
            not x[iid].get("annotator") or not y[iid].get("annotator") or
            x[iid]["annotator"] == y[iid]["annotator"] or
            any(r.get("stage")!="pre_consensus" for r in (x[iid], y[iid]))):
            raise ValueError(f"invalid independent pair: {iid}")
    return x,y


def comparison(x,y):
    out = []
    for iid in sorted(x):
        a,b = x[iid]["reference"],y[iid]["reference"]
        row = {"item_id":iid, "reviewers":[x[iid]["annotator"],y[iid]["annotator"]], "relations":{}}
        for rel in CORE:
            kind, key, bucket = ("class","object_id","objects") if rel == "R1" else ("type","region_id","regions")
            aa,bb = a["relations"][rel], b["relations"][rel]
            lists = [[e for e in ref[bucket] if e[key] in ob[key+"s"]] for ref,ob in ((a,aa),(b,bb))]
            matches = match_boxes(lists[0],lists[1],.5,kind_key=kind)
            row["relations"][rel] = {"a_state":aa["state"],"b_state":bb["state"],"a_count":len(lists[0]),
                                      "b_count":len(lists[1]),"iou50_matches":len(matches["pairs"])}
        out.append(row)
    return out


def write_rows(path, rows):
    path = Path(path)
    if path.exists():
        raise FileExistsError(path)
    path.write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in rows),encoding="utf-8")


def approve(x,y,consensus,decisions,items,version):
    safe_id(version)
    c,d = unique(jsonl(consensus),"item_id"),unique(jsonl(decisions),"item_id")
    catalog = unique(jsonl(items),"item_id")
    if set(c)!=set(x) or set(d)!=set(x):
        raise ValueError("consensus and decisions must cover every item in both independent files")
    result=[]
    for iid in sorted(c):
        r=c[iid]["reference"]
        decision=d[iid]
        if (decision.get("all_definite_instances_checked") is not True or not str(decision.get("note","")).strip()
                or c[iid].get("image_sha256")!=x[iid]["image_sha256"]
                or r.get("image_sha256")!=x[iid]["image_sha256"] or r.get("item_id")!=iid):
            raise ValueError(f"{iid}: explicit human consensus check and reasons required")
        r.update(annotation_status="Reviewed",reference_version=version,reviewers=[x[iid]["annotator"],y[iid]["annotator"]],
                 review_scope="core_instances",reviewed_fields=[*CORE,"forward_occlusion","lateral_occlusion"],
                 objects_reviewed=False,actions_reviewed=False,attributes_reviewed_fields=[],evidence_reviewed_fields=[],
                 instance_reviewed_fields=[k for k in CORE if r["relations"][k]["state"] in ("P","A")],
                 review_note=decision["note"])
        if not simple_polygon(r.get("driving_area")):
            raise ValueError(f"{iid}: invalid D polygon")
        all_ids={v.get("object_id", v.get("region_id")) for v in [*r["objects"],*r["regions"]]}
        verified=all_ids if decision.get("all_polygons_reviewed") is True else set(decision.get("polygon_reviewed_ids",[]))
        if verified-all_ids:
            raise ValueError(f"{iid}: unknown verified polygon ID")
        for entry in [*r["objects"],*r["regions"]]:
            entry["polygon_reviewed"]=entry.get("object_id",entry.get("region_id")) in verified
            if (entry.get("polygon_xy_norm") is not None or entry["polygon_reviewed"]) and not simple_polygon(entry.get("polygon_xy_norm")):
                raise ValueError(f"{iid}: invalid manually drawn polygon; correct before approval")
        errors=check_reference(r,catalog)
        if errors:
            raise ValueError(f"{iid}: {errors}")
        result.append(r)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--review-a",required=True);p.add_argument("--review-b",required=True)
    sub=p.add_subparsers(dest="cmd",required=True)
    c=sub.add_parser("compare");c.add_argument("--out",required=True);c.add_argument("--decisions-template",required=True)
    a=sub.add_parser("approve");a.add_argument("--consensus",required=True);a.add_argument("--decisions",required=True)
    a.add_argument("--items",default="backend/store/items.jsonl");a.add_argument("--version",required=True);a.add_argument("--out",required=True)
    z=p.parse_args();x,y=pair(z.review_a,z.review_b)
    if z.cmd=="compare":
        write_rows(z.out,comparison(x,y))
        write_rows(z.decisions_template,[{"item_id":i,"all_definite_instances_checked":False,"all_polygons_reviewed":False,"polygon_reviewed_ids":[],"note":""} for i in sorted(x)])
    else:
        write_rows(z.out,approve(x,y,z.consensus,z.decisions,z.items,z.version))
    print(f"{len(x)} items; independent files preserved")


if __name__=="__main__":
    main()
