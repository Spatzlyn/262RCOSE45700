#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
B=/data/aihub_71784/final_1210/benchmark_expansion
P="$PWD/benchmark_expand/final100.json"
echo "c17b163d90ae523d884c68b98ed7fc822a4c47d68c3464bc0222d83f4b0ddfae  $P" | sha256sum -c -
test -s "$B/selected.jsonl" || { echo "Missing $B/selected.jsonl"; exit 1; }
if tmux has-session -t '=eval100' 2>/dev/null; then echo 'eval100 running'; exit 1; fi
LOG=$(mktemp "$B/approved99.XXXXXX.log")
tmux new-session -d -s eval100 -c "$PWD" "bash benchmark_expand/finish100.sh '$P' > '$LOG' 2>&1 && touch '$LOG.success'"
echo "tail -f $LOG"
sleep 4
tail -15 "$LOG"
test -f "$LOG.success" || tmux has-session -t '=eval100'
