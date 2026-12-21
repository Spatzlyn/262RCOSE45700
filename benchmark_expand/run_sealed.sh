#!/usr/bin/env bash
set -euo pipefail
umask 077
S=$(realpath "${1:?provide the sealed directory}")
cd "$(dirname "$0")/.."
F=/data/aihub_71784/final_1210
export PYTHONPATH="$(cat "$F/extra_packages_path.txt")${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1
busy=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader)
if [[ -n "$busy" ]]; then echo "GPU busy $busy";exit 1;fi
/home/ubuntu/infer/.venv/bin/python -u -m benchmark_expand.evaluate "$S" "$F" /data/models/gemma-4-E4B-it /home/ubuntu/team1-model-1210-tools/models/gemma-3-4b-it/093f9f388b31de276ce2de164bdc2081324b9767
