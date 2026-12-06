"""Private, explicit handoff and scoped freeze for final Track 1 instance comparison.

Run from repository root. Keep original images, labels and pre-consensus answers on
the team server. This does not relax the original full-schema freeze gate.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from backend.app import store
from backend.scorer.quality import leak_check
from backend.scorer.score import canonical_hash
from backend.scorer.v11.contract import CORE, VERSION
from backend.scorer.v11.instances import METRIC_VERSION, reference_errors
from backend.scorer.v11.reference import check_reference
from backend.tools.prepare_independent_track1 import recording_key


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def jsonl(path):
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]


def unique(rows, key):
    result = {x[key]: x for x in rows}
    if len(result) != len(rows):
        raise ValueError(f"duplicate {key}")
    return result


def safe_id(x):
    if not isinstance(x, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", x):
        raise ValueError(f"invalid ID: {x!r}")
    return x


def check_split(split, items):
    if split.get("status") != "approved" or split.get("schema_version") != VERSION:
        raise ValueError("PM must approve split explicitly (status=approved, schema_version=1.1-review)")
    safe_id(split["version"])
    assign = split["assignments"]
    if set(assign.values()) - {"dev", "train", "test"}:
        raise ValueError("unknown split")
    if not leak_check(split, items)["passed"]:
        raise ValueError("source-group leak check failed")
    groups, hashes = {}, {}
    for iid, sp in assign.items():
        it = items[iid]
        if it.get("data_kind") != "real":
            raise ValueError("only real catalogue items can be in the independent split")
        digest = it["image_sha256"]
        group = recording_key(it["source_group_id"])
        if not re.fullmatch(r"[a-f0-9]{64}", digest) or digest in hashes:
            raise ValueError(f"invalid or duplicate image hash: {iid}")
        hashes[digest] = iid
        if group in groups and groups[group] != sp:
            raise ValueError(f"parent recording leak: {group}")
        groups[group] = sp
    existing = store.split("v11-pilot-dev-20261203") or {"assignments": {}}
    if any(assign.get(iid) != "dev" for iid in existing["assignments"]):
        raise ValueError("all previously exposed Pilot scenes must remain Dev")


def merge_catalog(proposed, split, dry):
    current = store.items()
    proposed = unique(jsonl(proposed), "item_id")
    split = read(split)
    for iid, item in proposed.items():
        safe_id(iid)
        if iid in current and current[iid] != item:
            raise ValueError(f"proposed catalog changes an existing item: {iid}")
    merged = {**current, **proposed}
    check_split(split, merged)
    sp = store.STORE / "splits" / f"{split['version']}.json"
    if sp.exists() and read(sp) != split:
        raise ValueError("split already exists; use a new version")
    if not dry:
        dst = store.STORE / "items.jsonl"
        tmp = dst.with_suffix(".jsonl.tmp")
        tmp.write_text("".join(json.dumps(x, ensure_ascii=False)+"\n" for x in merged.values()), encoding="utf-8")
        tmp.replace(dst)
        store.write_json(sp, split)
    return {"ok": True, "dry_run": dry, "new_items": len(set(proposed)-set(current)),
            "test_items": sum(x=="test" for x in split["assignments"].values())}


def freeze_path(version):
    return store.STORE / "splits" / f"{safe_id(version)}.instances.freeze.json"


def snapshot(version, require_reviews=None):
    split, items, refs = store.split(version), store.items(), store.references(VERSION)
    if not split:
        raise ValueError("unknown split")
    check_split(split, items)
    ids = sorted(i for i, s in split["assignments"].items() if s == "test")
    if not ids:
        raise ValueError("no Test items")
    support = {rel: 0 for rel in CORE}
    for iid in ids:
        r = refs.get(iid) or {}
        errors = check_reference(r, items) + reference_errors(r) if r else ["missing reference"]
        if r.get("annotation_status") != "Reviewed" or not set(CORE).issubset(r.get("reviewed_fields", [])):
            errors.append("all core states need review")
        for rel in CORE:
            state = (r.get("relations") or {}).get(rel, {}).get("state")
            if state in ("P", "A") and rel not in r.get("instance_reviewed_fields", []):
                errors.append(f"{rel}: exhaustive instance review missing")
            if state == "P":
                support[rel] += 1
        if require_reviews is not None:
            a, b = (x.get(iid) for x in require_reviews)
            if (not a or not b or not a.get("annotator") or a.get("annotator") == b.get("annotator")
                    or not b.get("annotator") or a.get("stage") != "pre_consensus"
                    or b.get("stage") != "pre_consensus"
                    or any(x.get("image_sha256") != items[iid]["image_sha256"] for x in (a, b))
                    or not {a.get("annotator"), b.get("annotator")}.issubset(r.get("reviewers", []))):
                errors.append("two distinct human pre-consensus records matching image/reviewers required")
        if errors:
            raise ValueError(f"{iid}: {errors}")
    if not all(support.values()):
        raise ValueError(f"positive scene support needed for all core relations: {support}")
    return {"scope": "core_relation_instances_only", "metric_version": METRIC_VERSION,
            "split_version": version, "item_ids": ids,
            "items_sha256": canonical_hash([items[i] for i in ids]),
            "references_sha256": canonical_hash([refs[i] for i in ids]),
            "split_sha256": canonical_hash(split), "positive_scene_support": support,
            "full_schema_frozen": False}


def freeze(version, review_a, review_b, dry=False):
    a, b = unique(jsonl(review_a), "item_id"), unique(jsonl(review_b), "item_id")
    result = snapshot(version, (a, b))
    result["pre_consensus_hashes"] = [canonical_hash(a), canonical_hash(b)]
    path = freeze_path(version)
    if path.exists() and read(path) != result:
        raise ValueError("existing frozen content differs; new split version required")
    if not dry and not path.exists():
        store.write_json(path, result)
    return result


def manifest(version, scope, item_ids=None):
    split, catalog = store.split(version), store.items()
    if not split:
        raise ValueError("unknown split")
    if scope == "test":
        if item_ids:
            raise ValueError("Test must use every frozen item")
        frozen = read(freeze_path(version))
        current = snapshot(version)
        if any(frozen.get(k) != v for k, v in current.items()):
            raise ValueError("frozen inputs/references changed; stop")
        ids = frozen["item_ids"]
        freeze_hash = canonical_hash(frozen)
    else:
        eligible = {i for i, s in split["assignments"].items() if s == "dev"}
        ids = sorted(set(item_ids or eligible))
        if not ids or set(ids)-eligible:
            raise ValueError("Dev subset must belong to existing Dev")
        freeze_hash = None
    return {"schema_version": VERSION, "split_version": version, "scope": scope,
            "freeze_hash": freeze_hash,
            "items": [{k: catalog[i][k] for k in ("item_id", "image_relpath", "image_sha256")} for i in ids]}


def validate_run(directory):
    d = Path(directory)
    meta = read(d/"run.json")
    run_id = safe_id(meta["run_id"])
    if meta.get("response_policy") != "first_response" or meta.get("schema_version") != VERSION:
        raise ValueError("requires v1.1 first-response run")
    m = read(d/"manifest.json")
    ids = [r["item_id"] for r in m["items"]]
    expected = manifest(m["split_version"], m["scope"], ids if m["scope"] == "dev" else None)
    if m != expected or meta.get("manifest_sha256") != canonical_hash(m):
        raise ValueError("manifest does not match frozen inputs")
    if not meta.get("model", {}).get("model_id") or not meta["model"].get("revision") or not meta.get("prompt") or not meta.get("decoding"):
        raise ValueError("model, revision, prompt and decoding metadata required")
    paths = {p.stem: p for p in (d/"predictions").glob("*.json")}
    if set(paths) != set(ids):
        raise ValueError("every request needs exactly one prediction/error record")
    predictions = {}
    for it in m["items"]:
        iid = safe_id(it["item_id"])
        r = read(paths[iid])
        if (r.get("item_id") != iid or r.get("status") not in ("ok", "error", "timeout")
                or r.get("parsed") is not None or r.get("attempt") != 1
                or r.get("input_sha256") != it["image_sha256"]
                or (r["status"] == "ok" and (not isinstance(r.get("raw_text"), str)
                                             or not isinstance(r.get("output_text"), str)))):
            raise ValueError(f"{iid}: invalid first-response record")
        predictions[iid] = r
    out = {**meta, "data_kind": "real", "status": "imported", "split_version": m["split_version"],
           "data_version": {"scope": m["scope"], "freeze_hash": m["freeze_hash"], "manifest_sha256": canonical_hash(m)}}
    return run_id, out, ids, predictions


def import_run(directory, dry=False):
    run_id, meta, ids, predictions = validate_run(directory)
    rd = store.run_dir(run_id)
    if rd.exists():
        raise ValueError("run directory already exists; never overwrite historical runs")
    if not dry:
        for iid, row in predictions.items():
            store.write_json(rd/"predictions"/f"{iid}.json", row)
        store.write_json(rd/"requests.json", [{"item_id": i, "data_kind": "real"} for i in ids])
        store.write_json(rd/"run.json", meta)
    return {"ok": True, "dry_run": dry, "run_id": run_id, "n": len(ids)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sp = p.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("catalog"); c.add_argument("--items", required=True); c.add_argument("--split", required=True)
    s = sp.add_parser("approve-split"); s.add_argument("--proposed", required=True); s.add_argument("--test-ids", required=True); s.add_argument("--out", required=True)
    f = sp.add_parser("freeze"); f.add_argument("--split-version", required=True); f.add_argument("--review-a", required=True); f.add_argument("--review-b", required=True)
    m = sp.add_parser("manifest"); m.add_argument("--split-version", required=True); m.add_argument("--scope", choices=["dev", "test"], required=True); m.add_argument("--out", required=True); m.add_argument("--item-id", action="append")
    r = sp.add_parser("import-run"); r.add_argument("directory")
    for sub in (c, f, r):
        sub.add_argument("--dry-run", action="store_true")
    a = p.parse_args()
    if a.cmd == "catalog":
        out = merge_catalog(a.items, a.split, a.dry_run)
    elif a.cmd == "approve-split":
        out = read(a.proposed)
        proposed = {i for i,s in out["assignments"].items() if s=="test"}
        ids = [x.strip() for x in Path(a.test_ids).read_text(encoding="utf-8").splitlines() if x.strip()]
        if not ids or len(set(ids))!=len(ids) or set(ids)-proposed:
            raise ValueError("one distinct proposed Test item ID per line required")
        out["assignments"].update({i: "dev" for i in proposed-set(ids)})
        out["status"] = "approved"
        out["note"] = "Human PM/data selection before inference; unselected candidates remain Dev"
        path = Path(a.out)
        if path.exists():
            raise FileExistsError(path)
        store.write_json(path, out)
    elif a.cmd == "freeze":
        out = freeze(a.split_version, a.review_a, a.review_b, a.dry_run)
    elif a.cmd == "manifest":
        out = manifest(a.split_version, a.scope, a.item_id)
        path = Path(a.out)
        if path.exists():
            raise ValueError("output exists")
        store.write_json(path, out)
    else:
        out = import_run(a.directory, a.dry_run)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
