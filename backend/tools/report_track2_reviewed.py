"""Summarize a reviewed-only Track 2 store. Optional full first-response run."""
import argparse
import json
from statistics import mean

from backend.app import track2_store as store
from backend.scorer.track2 import baselines, ground_truth, score_item


def report(run=None):
    items, refs = store.items(), store.references()
    if not items or set(items) != set(refs):
        raise ValueError("use the separate reviewed store")
    if run:
        ids = [r["item_id"] for r in store.requests(run)]
        if len(ids) != len(items) or set(ids) != set(items) or not store.official_allowed(run) or store.run_meta(run).get("data_kind")!="real":
            raise ValueError("expected a full first-response run")
        predictions = store.predictions(run)
    groups = {}
    for iid, item in items.items():
        ref = refs[iid]
        gt = ground_truth(item, ref)
        if not gt["eligible"]:
            raise ValueError("ineligible reference: " + iid)
        row = dict(baselines(item, ref), clip=item["clip_id"])
        if run:
            score = score_item(item, ref, predictions.get(iid))
            row.update(correct=score["selection"]["correct"], iou=score["localization"]["iou"],
                       acc50=score["localization"]["acc50"], valid_id=score["selection"]["valid"],
                       valid_box=score["localization"]["valid"])
        for group in ("all", "multiple" if len(item["candidates"])>1 else "single",
                      "time_"+gt["bin"], item["clip_id"]):
            groups.setdefault(group, []).append(row)
    result = {}
    for group, rows in groups.items():
        r = dict(n=len(rows), clips=len({a["clip"] for a in rows}))
        for key in rows[0]:
            if key != "clip":
                r[key] = round(mean(a[key] for a in rows),6)
        result[group] = r
    return dict(run=run, groups=result)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run")
    print(json.dumps(report(p.parse_args().run),ensure_ascii=False,indent=2))
