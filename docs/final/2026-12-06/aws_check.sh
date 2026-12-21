#!/usr/bin/env bash
# Run at checkout root. Does not launch inference or modify an official split.
set -eu
umask 077
F=/data/aihub_71784/final_1210
T="$F/track2_expansion"
R="$T/reviewed20"
cd "$(git rev-parse --show-toplevel)"
echo '=== Existing handoffs, environments and checkpoints ==='
find /home/ubuntu /data -type f \( -name items_proposed.jsonl -o -name split_approved.json -o -name test_manifest.json -o -name pyvenv.cfg -o -name '*.freeze.json' \) -print 2>/dev/null | head -100
python3 - "$F" <<'PY'
import hashlib,json,sys
from pathlib import Path
root=Path(sys.argv[1])
wanted={}
for key in 'ab':
    d=json.loads((root/f'model/dev_{key}_selfcheck01/run.json').read_text())
    m=d['model']
    print(key,m.get('model_id'),m.get('revision'),d.get('decoding'),d.get('prompt'))
    wanted[m.get('config_sha256')]=key
for base in (Path('/data'),Path('/home/ubuntu')):
    for p in base.rglob('config.json'):
        try:
            key=wanted.get(hashlib.sha256(p.read_bytes()).hexdigest())
            if key and list(p.parent.glob('*.safetensors')):
                print('Checkpoint config match',key,p.parent)
        except OSError:
            pass
PY
if [ ! -d "$R" ] && [ -f "$T/Track2_Reviewed_20.zip" ]; then
  (cd "$T" && echo 'badbada2ff2cc7f6ccb63692a087004b3c2e1f606ce0de2921fadfffe8896b0c  Track2_Reviewed_20.zip' | sha256sum -c -)
  unzip -qn "$T/Track2_Reviewed_20.zip" -d "$R"
fi
if [ -d "$R" ]; then
  (cd "$R" && sha256sum --quiet -c SHA256SUMS)
  echo 'Reviewed20 package checks passed'
else
  echo 'Reviewed20 package missing'
fi
sha256sum "$F/consensus_proposal.jsonl"
PY="${PY:-$HOME/infer/.venv/bin/python}"
if [ ! -x "$PY" ]; then PY=python3; fi
echo "Python $PY"
if "$PY" -c 'import av,PIL'; then
  tmp=$(mktemp -d "$T/check.XXXXXX")
  echo "Input audit $tmp"
  check() {
    "$PY" ai_model/track2/run_track2_v2.py --check-only --video-root /data/aihub_597/2.Validation --mode "$1" --candidates-json "$2" --out "$tmp/$1"
    python3 - "$tmp/$1/input_summary.json" "$3" <<'PY'
import sys,json
rows=json.load(open(sys.argv[1]))
assert len(rows)==int(sys.argv[2]) and all(r['status']=='input_verified' for r in rows)
print('Verified',len(rows))
PY
  }
  if [ -d "$R" ]; then check original "$R/input_all.json" 20; fi
  check early-single "$T/early7/input.json" 7
  check early-history "$T/early7/input.json" 7
else
  echo 'Video check pending. Set PY to the inference Python.'
fi
if [ ! -f "$F/test_manifest.json" ]; then
  python3 -m backend.tools.kakao_diagnostic prepare "$F"
  echo 'Diagnostic inputs prepared. No predictions generated.'
else
  echo 'Existing Test manifest found. Check freeze with backend before running.'
fi
