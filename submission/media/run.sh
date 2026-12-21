#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
F=/data/aihub_71784/final_1210
P=/home/ubuntu/infer/.venv/bin/python
export PYTHONPATH="$PWD:$(cat "$F/extra_packages_path.txt")${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONUNBUFFERED=1 HF_HUB_OFFLINE=1
command -v ffmpeg
"$P" -c "import av,PIL; from benchmark_expand.diagnosis.check import validate"
df -h "$F"
W=$(mktemp -d "$F/media_XXXXXX")
echo "Output $W"
if "$P" submission/media/export.py "$W/Team1_AWS" --api "${TEAM1_API:-http://127.0.0.1:8888}"; then
 echo COMPLETE >"$W/status"
else
 echo CHECK >"$W/status"
fi
if [[ -s "$W/Team1_AWS.zip" ]]; then
 (cd "$W"; sha256sum Team1_AWS.zip >Team1_AWS.zip.sha256)
 ln -sfnT "$W" "$F/media_latest_1211"
 cat "$W/Team1_AWS/CHECK.json"
 echo "DOWNLOAD $W/Team1_AWS.zip"
 cat "$W/status"
else
 echo "FAILED. See log above. No new download link."
 exit 1
fi
