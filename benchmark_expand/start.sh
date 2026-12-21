#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
F=/data/aihub_71784/final_1210
PY=/home/ubuntu/infer/.venv/bin/python
OUT="$F/benchmark_expansion"
LOG="$F/benchmark_build.log"
if [[ ${1:-} != worker ]]; then
  if [[ -f "$OUT/ReviewPack.zip" && -f "$OUT/COMPLETE" ]]; then
    echo "Already built: $OUT"; cat "$OUT/stats.json"; exit 0
  fi
  "$PY" -c 'from PIL import Image'
  if ! tmux has-session -t benchdata 2>/dev/null; then
    tmux new-session -d -s benchdata -c "$PWD" "bash benchmark_expand/start.sh worker >> '$LOG' 2>&1"
  fi
  sleep 2
  tail -15 "$LOG"
  exit 0
fi
exec 9>"$F/.benchdata.lock"
flock -n 9 || exit 1
trap 'echo BUILD_FAILED at line $LINENO' ERR
if [[ -e "$OUT" ]]; then echo "Existing output retained: $OUT";exit 1;fi
TMP=$(mktemp -d "$F/.build.XXXXXX")
echo "CPU build $(date) $TMP"
nice -n 10 "$PY" -u -m benchmark_expand.build /data/aihub_71784 "$TMP/data"
"$PY" -m zipfile -t "$TMP/data/ReviewPack.zip"
"$PY" -m zipfile -t "$TMP/data/SourceBenchmark.zip"
touch "$TMP/data/COMPLETE"
mv -T "$TMP/data" "$OUT"
rmdir "$TMP"
echo "READY $OUT/ReviewPack.zip"
