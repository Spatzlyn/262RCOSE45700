#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
B=/data/aihub_71784/final_1210/benchmark_expansion
test -s "$B/final100_rechecked.json" || { echo 'Missing final100_rechecked.json'; exit 1; }
if tmux has-session -t '=eval100' 2>/dev/null; then echo 'eval100 running'; exit 1; fi
D=$(mktemp -d "$B/eval100.XXXXXX")
cp "$B/final100_rechecked.json" "$D/input.json"
tmux new-session -d -s eval100 -c "$PWD" "bash benchmark_expand/finish100.sh '$D/input.json' > '$D/run.log' 2>&1 && touch '$D/success'"
echo "tail -f $D/run.log"
sleep 3
tail -15 "$D/run.log"
test -f "$D/success" || tmux has-session -t '=eval100'
