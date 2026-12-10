#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
F=/data/aihub_71784/final_1210
if tmux has-session -t '=media1211' 2>/dev/null; then
 echo 'Already running. See media1211.log'; exit 0
fi
if (( $(df -Pk "$F" | awk 'END {print $4}') < 10485760 )); then echo 'Check free disk space (allow 10 GiB for source copies and ZIP)'; exit 1; fi
log=$(mktemp "$F/media1211.XXXXXX.log")
ln -sfnT "$log" "$F/media1211.log"
tmux new-session -d -s media1211 -c "$PWD" "bash submission/media/run.sh >'$log' 2>&1"
sleep 3
tail -15 "$log"
echo "Log: $log"
