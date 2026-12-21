#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
B=/data/aihub_71784/final_1210/benchmark_expansion
PY=/home/ubuntu/infer/.venv/bin/python
exec 9>"$B/.finish100.lock"
flock -n 9 || { echo "Already running"; exit 1; }
O=$("$PY" -m benchmark_expand.hundred seal "$B" "${1:-$B/final100.json}")
cat "$O/audit.json"
if [[ ! -d "$O/base50" && ! -d "$O/contrast50" ]]; then echo 'No approved scenes';exit 1;fi
for s in base50 contrast50; do
  if [[ -d "$O/$s/sealed" ]]; then bash benchmark_expand/run_sealed.sh "$O/$s/sealed";fi
done
"$PY" -m benchmark_expand.hundred metrics "$O"
if grep -q '"attention"' "$O/human.json"; then
  export PYTHONPATH="$(cat /data/aihub_71784/final_1210/extra_packages_path.txt)${PYTHONPATH:+:$PYTHONPATH}"
  "$PY" -m benchmark_expand.attention "$O"
fi
"$PY" - "$O" <<'PY'
from pathlib import Path
import sys,zipfile
o=Path(sys.argv[1])
with zipfile.ZipFile(o/'Results100.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in o.rglob('*'):
  if p.is_file() and p.suffix in ('.json','.csv','.tsv'):z.write(p,p.relative_to(o))
print(o/'Results100.zip')
PY
