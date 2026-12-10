#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
F=/data/aihub_71784/final_1210
bash benchmark_expand/start.sh
while tmux has-session -t benchdata 2>/dev/null; do
  sleep 15
  tail -1 "$F/benchmark_build.log"
done
if [[ ! -f "$F/benchmark_expansion/COMPLETE" ]]; then
  tail -35 "$F/benchmark_build.log"
  exit 1
fi
ls -lh "$F/benchmark_expansion/"*.zip
