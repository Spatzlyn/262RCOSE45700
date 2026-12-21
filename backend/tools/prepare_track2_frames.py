"""Rebuild missing decision frame images (original resolution, exact 0-based index)."""
import argparse
import json
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path

from PIL import Image

from .track2_data import _render


def prepare(store, video_root):
    rows = [json.loads(x) for x in (store/"track2"/"items.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    groups = defaultdict(list)
    for r in rows:
        groups[r["clip_id"]].append(r)
    root = video_root.resolve()
    out = store/"track2"/"frames"
    out.mkdir(parents=True,exist_ok=True)
    for clip, records in groups.items():
        path = (root/records[0]["video_relpath"]).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f"{clip}: video missing")
        indices=sorted({r["decision_frame_index"] for r in records})
        expr="+".join(f"eq(n\\,{i})" for i in indices)
        with tempfile.TemporaryDirectory() as d:
            tmp=Path(d)
            subprocess.run(["ffmpeg","-v","error","-i",str(path),"-map","0:v:0","-vf","select="+expr,
                            "-fps_mode","passthrough","-q:v","2",str(tmp/"%03d.jpg")],check=True)
            frames=sorted(tmp.glob("*.jpg"))
            if len(frames)!=len(indices):
                raise ValueError(f"{clip}: selected frame count mismatch")
            mapping=dict(zip(indices,frames))
            for r in records:
                iid=r["item_id"]; frame=mapping[r["decision_frame_index"]]
                if not (out/f"{iid}.jpg").exists() and not (out/f"{iid}_numbered.jpg").exists():
                    with Image.open(frame) as image:
                        if image.size!=(r["width"],r["height"]):
                            raise ValueError(f"{iid}: dimensions differ")
                    _render(frame,r["candidates"],out/f"{iid}.jpg",out/f"{iid}_numbered.jpg")
                elif not ((out/f"{iid}.jpg").is_file() and (out/f"{iid}_numbered.jpg").is_file()):
                    raise ValueError(f"{iid}: incomplete existing pair; use new staging Store")
                with Image.open(out/f"{iid}.jpg") as im:
                    if im.size!=(r["width"],r["height"]):
                        raise ValueError(f"{iid}: existing image size differs")
    return {"n_decisions":len(rows),"frame_pairs":sum((out/f"{r['item_id']}.jpg").is_file() and
                                                      (out/f"{r['item_id']}_numbered.jpg").is_file() for r in rows)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--store",type=Path,required=True);p.add_argument("--video-root",type=Path,required=True)
    a=p.parse_args();print(json.dumps(prepare(a.store,a.video_root),ensure_ascii=False))


if __name__=="__main__":
    main()
