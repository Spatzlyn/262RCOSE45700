"""Private frame-index review packet for human Track 2 event/target annotation.

Uses ffmpeg/ffprobe, exact decoded frame order, no model predictions or Draft GT.
"""
import argparse
import json
import subprocess
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

from .transcode_track2_videos import probe, sha


def build(items_path, video_root, out):
    items = [json.loads(x) for x in items_path.read_text(encoding="utf-8").splitlines() if x.strip()]
    if not items or out.exists():
        raise ValueError("nonempty input and new output directory required")
    groups = defaultdict(list)
    for r in items:
        groups[r["clip_id"]].append(r)
    root = video_root.resolve()
    clips = []
    for clip, rows in sorted(groups.items()):
        first = rows[0]
        path = (root/first["video_relpath"]).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f"{clip}: missing video")
        info = probe(path)
        if (info["frames"] != first["n_frames"] or Fraction(info["fps"]) != first["fps"]
                or [info["width"],info["height"]] != [first["width"],first["height"]]
                or any(r["video_relpath"] != first["video_relpath"] for r in rows)):
            raise ValueError(f"{clip}: frame count / fps / dimensions mismatch {info}")
        clips.append({"clip":clip,"source_sha256":sha(path),"n_frames":info["frames"],"fps":first["fps"],
                      "width":info["width"],"height":info["height"],
                      "items":[{k:r[k] for k in ("item_id","label_frame","candidates")} for r in sorted(rows,key=lambda r:r["label_frame"])]})
    out.mkdir(parents=True,exist_ok=False)
    for clip in clips:
        folder = out/clip["clip"]
        folder.mkdir()
        src = root/groups[clip["clip"]][0]["video_relpath"]
        subprocess.run(["ffmpeg","-v","error","-i",str(src),"-map","0:v:0","-vf","scale=960:-2",
                        "-fps_mode","passthrough","-start_number","1","-q:v","3",str(folder/"%03d.jpg")],check=True)
        if len(list(folder.glob("*.jpg"))) != clip["n_frames"]:
            raise ValueError(f"{clip['clip']}: extracted frame count mismatch")
    template=(Path(__file__).resolve().parents[2]/"data_v11"/"track2_review_template.html").read_text(encoding="utf-8")
    (out/"review.html").write_text(template.replace("__CLIPS__",json.dumps(clips).replace("<","\\u003c")),encoding="utf-8")
    (out/"source_manifest.json").write_text(json.dumps(clips,ensure_ascii=False,indent=2),encoding="utf-8")
    return {"n_clips":len(clips),"n_decisions":len(items),"out":str(out)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--items",type=Path,default=Path("backend/store/track2/items.jsonl"))
    p.add_argument("--video-root",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();print(json.dumps(build(a.items,a.video_root,a.out),ensure_ascii=False))


if __name__=="__main__":
    main()
