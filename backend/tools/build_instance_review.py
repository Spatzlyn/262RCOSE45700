"""Generate a private, standalone, input-only instance annotation HTML."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
from PIL import Image


def build(items, images_root, output, item_ids):
    if output.exists():
        raise FileExistsError(output)
    catalog = {i["item_id"]: i for i in items if i.get("data_kind") == "real"}
    if not item_ids or len(set(item_ids)) != len(item_ids) or set(item_ids)-catalog.keys():
        raise ValueError("explicit known unique real item IDs required")
    payload = []
    root = images_root.resolve()
    for iid in item_ids:
        it = catalog[iid]
        path = (root/it["image_relpath"]).resolve()
        if not path.is_relative_to(root) or hashlib.sha256(path.read_bytes()).hexdigest() != it["image_sha256"]:
            raise ValueError(f"image path/hash mismatch: {iid}")
        with Image.open(path) as im:
            buf = io.BytesIO()
            im.convert("RGB").save(buf, format="JPEG", quality=92)
        payload.append({"item_id": iid, "image_sha256": it["image_sha256"],
                        "width": im.width, "height": im.height,
                        "image": base64.b64encode(buf.getvalue()).decode()})
    template = (Path(__file__).resolve().parents[2]/"data_v11"/"instance_review_template.html").read_text(encoding="utf-8")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(template.replace("__ITEMS__", json.dumps(payload).replace("<", "\\u003c")), encoding="utf-8")
    return len(payload)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--items", type=Path, default=Path("backend/store/items.jsonl"))
    p.add_argument("--images-root", type=Path, required=True)
    p.add_argument("--item-id", action="append", default=[])
    p.add_argument("--assignments", type=Path)
    p.add_argument("--split", choices=("test", "dev"), default="test")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    rows = [json.loads(x) for x in a.items.read_text(encoding="utf-8").splitlines() if x.strip()]
    ids = a.item_id
    if a.assignments:
        if ids:
            p.error("choose item-id or assignments")
        ids = sorted(i for i, s in json.loads(a.assignments.read_text())["assignments"].items() if s == a.split)
    print(f"{build(rows, a.images_root, a.out, ids)} private images; no GT or model output included")


if __name__ == "__main__":
    main()
