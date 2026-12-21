#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
F=/data/aihub_71784/final_1210
O="$F/validation_v2"
P=/home/ubuntu/infer/.venv/bin/python
mkdir -p "$O"
export PYTHONPATH="$(cat "$F/extra_packages_path.txt")${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1 PYTHONUNBUFFERED=1
mode=${1:-start}
case "$mode" in
  start) bash benchmark_expand/validation.sh pack; bash benchmark_expand/validation.sh dev; exit;;
  pack|dev|newphotos|newvideos|scorephotos) ;;
  *) exit 2;;
esac
if [[ ${2:-} != worker ]]; then
  if tmux has-session -t "=val_$mode" 2>/dev/null; then echo "Already running $mode"; exit 0; fi
  tmux new-session -d -s "val_$mode" -c "$PWD" "bash benchmark_expand/validation.sh $mode worker >> '$O/$mode.log' 2>&1"
  sleep 2
  echo "tail -f $O/$mode.log"
  tail -12 "$O/$mode.log"
  exit 0
fi
trap 'echo "FAILED $mode line $LINENO"' ERR
echo "START $mode $(date -Is) $PWD"
if [[ $mode == pack ]];then
  "$P" -m benchmark_expand.expand_validation photos
  "$P" -m benchmark_expand.blind_review
  "$P" -m benchmark_expand.expand_validation videos
  ls -lh "$O"/*.zip
  echo COMPLETE_pack
  exit
fi
exec 9>"$O/.gpu.lock"
flock 9
busy=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader)
if [[ $mode != scorephotos && -n $busy ]];then echo "GPU busy. Retry later: $busy";exit 1;fi
if [[ $mode == dev ]];then
  "$P" -m benchmark_expand.improve_video dev
  for m in a b;do
    "$P" -m benchmark_expand.improve_photo revised "$m" dev99
    "$P" -m benchmark_expand.improve_photo score "$m" dev99
  done
elif [[ $mode == newphotos ]];then
  for m in a b;do
    for v in baseline revised;do "$P" -m benchmark_expand.improve_photo "$v" "$m" new120;done
  done
  echo 'Predictions only. Keep closed until review is signed.'
elif [[ $mode == newvideos ]];then
  "$P" -m benchmark_expand.improve_video new
else
  for m in a b;do "$P" -m benchmark_expand.improve_photo score "$m" new120;done
fi
"$P" - "$O" "$mode" <<'PY'
from pathlib import Path
import sys,zipfile
o=Path(sys.argv[1]);m=sys.argv[2]
parts={'dev':['video_runs/reviewed20','photo_runs/dev99'],'newphotos':['photo_runs/new120'],'scorephotos':['photo_runs/new120','approved120.json','review_lock.json'],'newvideos':['video_runs/new_video','new_video','approved_video.json']}[m]
f=o/(m+'_results.zip')
with zipfile.ZipFile(f.with_suffix('.part'),'w',zipfile.ZIP_DEFLATED) as z:
 for name in parts:
  p=o/name
  for q in ([p] if p.is_file() else sorted(p.rglob('*'))):
   if q.suffix in ('.json','.csv'):z.write(q,q.relative_to(o))
f.with_suffix('.part').replace(f);print(f)
PY
echo "COMPLETE_$mode $(date -Is)"
