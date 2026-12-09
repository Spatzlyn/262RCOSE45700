#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
F=/data/aihub_71784/final_1210
PY=/home/ubuntu/infer/.venv/bin/python
A=/data/models/gemma-4-E4B-it
B=/home/ubuntu/team1-model-1210-tools/models/gemma-3-4b-it/093f9f388b31de276ce2de164bdc2081324b9767
LOG="$F/track1_followup.log"
export PYTHONPATH="$(cat "$F/extra_packages_path.txt")${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONUNBUFFERED=1
export HF_HUB_OFFLINE=1
if [[ ${1:-} != worker ]]; then
  for file in "$A/config.json" "$B/config.json" "$F/diagnostic_input.json" "$F/consensus_proposal.jsonl"; do
    [[ -r "$file" ]] || { echo "Missing $file"; exit 1; }
  done
  "$PY" -c 'from ai_model.track1.followup import run; import torch; assert torch.cuda.is_available()'
  if tmux has-session -t team1zoom 2>/dev/null; then
    echo 'Already running'
  else
    tmux new-session -d -s team1zoom -c "$PWD" "bash ai_model/track1/start_followup.sh worker >> '$LOG' 2>&1"
  fi
  sleep 3
  tail -20 "$LOG"
  exit 0
fi
exec 9>"$F/.followup.lock"
flock -n 9 || exit 1
date
busy=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader)
if [[ -n "$busy" ]]; then echo "GPU busy: $busy"; exit 1; fi
for key in a b; do
  model="$A"
  if [[ "$key" == b ]]; then model="$B"; fi
  "$PY" -m ai_model.track1.followup "$F" "$key" "$model" || echo "Failed model $key. See traceback."
done
"$PY" -m ai_model.track1.followup "$F" score
echo FOLLOWUP_COMPLETE
date
