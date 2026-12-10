#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
F=/data/aihub_71784/final_1210
D=$F/validation_v2
P=/home/ubuntu/infer/.venv/bin/python
export PYTHONPATH="$PWD:$(cat "$F/extra_packages_path.txt")${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1 PYTHONUNBUFFERED=1
"$P" -m unittest benchmark_expand.diagnosis.test_check
exec 9>"$D/.gpu.lock"
flock -n 9 || { echo 'Another validation job holds the GPU lock'; exit 1; }
busy=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader)
[[ -z "$busy" ]] || { echo "GPU busy: $busy"; exit 1; }
if [[ $# == 0 ]]; then set -- video; fi
for arm in "$@"; do
  "$P" -m benchmark_expand.diagnosis.dev "$arm"
  echo "COMPLETE $arm"
done
