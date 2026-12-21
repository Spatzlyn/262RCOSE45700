"""Audit source Polygon topology without altering any annotation.

Install shapely in the analysis environment. Not used by the historical
scorer. Source contours stay unreviewed regardless of numeric validity.
"""
import argparse
import csv
import json
from pathlib import Path

from shapely.geometry import Polygon, MultiPolygon
from shapely.validation import explain_validity


def geometry(components):
    ps=[Polygon(c[0], c[1:]) for c in components]
    return ps[0] if len(ps)==1 else MultiPolygon(ps)


def polygon_iou(a, b):
    ga,gb=geometry(a),geometry(b)
    if not ga.is_valid or not gb.is_valid or ga.is_empty or gb.is_empty:
        raise ValueError("invalid geometry; review before scoring")
    den=ga.union(gb).area
    return ga.intersection(gb).area/den if den>0 else 0.0


def audit(source):
    rows=[]
    for image in (json.loads(l) for l in source.read_text(encoding="utf-8").splitlines() if l.strip()):
        for obj in image["objects"]:
            g=geometry(obj["polygon_components_xy_norm"])
            rows.append({"item_id":image["item_id"],"object_id":obj["source_object_id"],
                         "source_class":obj["source_class"],"coordinate_bounds_valid":obj["geometry_bounds_valid"],
                         "topology_valid":g.is_valid and not g.is_empty and g.area>0,
                         "topology_reason":explain_validity(g),"review_status":"unreviewed_original"})
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    rows=audit(a.source)
    with a.out.open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(json.dumps({"objects":len(rows),"valid_topology":sum(x["topology_valid"] for x in rows),
                      "invalid_topology":sum(not x["topology_valid"] for x in rows)},ensure_ascii=False))


if __name__=="__main__":
    main()
