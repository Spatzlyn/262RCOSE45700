#!/usr/bin/env bash
# Build the 12/10 staging store from the production store + release additions + Track 2 reviewed20,
# then run the release API on 127.0.0.1:8890. Production (/data/backend-store, port 8888) is not touched.
#   bash backend/deploy/stage_final_1210.sh <scorer_commit>
set -euo pipefail
C=~/team1-backend-1210
PY=~/backend/.venv-final/bin/python
F=/data/aihub_71784/final_1210
STG=$F/store_staging_1210
V=/data/aihub_597/2.Validation
R20=$F/track2_expansion/reviewed20/store/track2
SC=${1:?scorer commit}
cd "$C"

echo "== 1. staging store = copy of production"
[ -e "$STG" ] && sudo mv "$STG" "$STG.prev_$(date +%H%M%S)"
sudo cp -a /data/backend-store "$STG"
sudo rm -rf "$STG/results" "$STG/track2/results" "$STG/cache"
sudo chown -R 1000:1000 "$STG"

echo "== 2. merge release Track 1 additions and Track 2 reviewed20 (add-only, history kept)"
"$PY" - "$STG" "$R20" <<'EOF'
import json, shutil, sys
from pathlib import Path
stg, r20 = Path(sys.argv[1]), Path(sys.argv[2])
rel = Path("backend/store")
rd = lambda p: {json.loads(l)["item_id"]: json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()} if p.exists() else {}
wr = lambda p, rows: p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows.values()), encoding="utf-8")
# Track 1: release-only v1.1 references, their history and the 12/03 split (no existing row is changed)
cur, new = rd(stg / "references_v11.jsonl"), rd(rel / "references_v11.jsonl")
added = [i for i in new if i not in cur]
for i in added: cur[i] = new[i]
wr(stg / "references_v11.jsonl", cur)
for src in list((rel / "reference_history_v11").rglob("*.json")) + [rel / "splits" / "v11-pilot-dev-20261203.json"]:
    dst = stg / src.relative_to(rel)
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, dst)
print("track1 refs added:", added)
# Track 2: add new items, set reviewed references (Draft kept in history), copy run expansion20
t2 = stg / "track2"
items, ritems = rd(t2 / "items.jsonl"), rd(r20 / "items.jsonl")
new_items = [i for i in ritems if i not in items]
for i in new_items: items[i] = ritems[i]
wr(t2 / "items.jsonl", items)
refs, rrefs = rd(t2 / "references.jsonl"), rd(r20 / "references.jsonl")
replaced = [i for i in rrefs if i in refs and refs[i] != rrefs[i]]
for i, r in rrefs.items():
    h = t2 / "reference_history" / i / f"{r['reference_version']}.json"
    h.parent.mkdir(parents=True, exist_ok=True)
    if not h.exists(): h.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    refs[i] = r
wr(t2 / "references.jsonl", refs)
src_run, dst_run = r20 / "runs" / "expansion20", t2 / "runs" / "expansion20"
if not dst_run.exists(): shutil.copytree(src_run, dst_run)
print("track2 items added:", len(new_items), "references set Reviewed:", len(rrefs), "(replaced Draft:", len(replaced), ")")
EOF
sudo chown -R 1000:1000 "$STG"

echo "== 3. browser-playable videos and decision frames for the new clips"
sudo -u '#1000' "$PY" backend/tools/transcode_track2_videos.py --store "$STG" --video-root "$V"
sudo -u '#1000' "$PY" -m backend.tools.prepare_track2_frames --store "$STG" --video-root "$V"

echo "== 4. build release image and run staging API on 127.0.0.1:8890"
sudo docker build -q -t road-vlm-final:1210 --build-arg SCORER_COMMIT="$SC" -f backend/Dockerfile . > /tmp/stage_build.log 2>&1 || { tail -30 /tmp/stage_build.log; exit 1; }
sudo docker rm -f road-vlm-staging >/dev/null 2>&1 || true
sudo docker run -d --name road-vlm-staging -p 127.0.0.1:8890:8888 \
  -e IMAGE_ROOT=/data/images -e VIDEO_ROOT=/data/videos -e BOOTSTRAP_B=2000 \
  -v "$STG":/app/backend/store -v /data/aihub_71784/images:/data/images:ro -v "$V":/data/videos:ro \
  road-vlm-final:1210 >/dev/null
for i in $(seq 1 30); do curl -sf localhost:8890/api/health >/dev/null && break; sleep 2; done
curl -sf localhost:8890/api/health; echo
