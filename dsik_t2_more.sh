#!/usr/bin/env bash
# Run with bash from an archive of this experiment branch. Only the optional
# download action contacts AI Hub, using an existing authorized aihubshell.
set -euo pipefail
set +x
umask 077
here=$(cd -- "$(dirname -- "$0")" && pwd -P)
base="$HOME/dsik-t2-1217"
py="${DSIK_PYTHON:-$HOME/infer/.venv/bin/python}"
train="${DSIK_TRAIN:-$base/training}"
work="${DSIK_REVIEW:-$base/intake}"
port="${DSIK_PORT:-8787}"
mkdir -p -- "$base"
if [[ ! -x "$py" ]]; then echo "Python 경로 확인 필요 $py" >&2; exit 1; fi
intake() { "$py" -u "$here/dsik_t2_intake.py" "$@" --work "$work"; }
run() { "$py" -u "$here/dsik_track2.py" "$@"; }
download() {
  local cli key
  cli=${AIHUBSHELL:-$(command -v aihubshell || true)}
  if [[ -z "$cli" && -x "$HOME/aihubshell" ]]; then cli="$HOME/aihubshell"; fi
  if [[ -z "$cli" || ! -x "$cli" ]]; then
    echo "AI Hub 공식 aihubshell이 필요합니다. 경로가 다르면 AIHUBSHELL=/절대경로/aihubshell 을 지정하세요." >&2
    echo "또는 AI Hub 597의 509343, 509301 ZIP 두 개를 $train 에 놓고 review를 실행하세요." >&2
    return 1
  fi
  cli=$(realpath -- "$cli")
  mkdir -p -- "$train"
  if [[ -n "$(find "$train" -type f -print -quit)" ]]; then
    echo "이미 파일이 있어 다운로드를 생략합니다. 두 ZIP을 확인한 후 review를 실행하세요." >&2; return 1
  fi
  key="${AIHUB_APIKEY:-${AIHUB_API_KEY:-}}"
  if [[ -z "$key" ]]; then
    read -r -s -p 'AI Hub API 키 입력 (터미널에서만 입력, 화면에 표시되지 않음) ' key </dev/tty
    printf '\n'
  fi
  [[ -n "$key" ]] || return 1
  (cd -- "$train" && "$cli" -mode d -datasetkey 597 -filekey 509343,509301 -aihubapikey "$key")
  unset key
}
review() {
  if [[ ! -f "$work/inventory.json" ]]; then intake index --source "$train"; fi
  intake review --port "$port"
}
case "${1:-help}" in
  paired)
    if [[ -f "$base/paired/summary.json" ]]; then run status; else run start; fi
    ;;
  check) run check ;;
  status) run status ;;
  download) download; review ;;
  review) review ;;
  local|transfer)
    domain="$1"
    sealed="$work/sealed_$domain"
    if [[ ! -d "$sealed" ]]; then intake seal --domain "$domain"; fi
    name=$(basename "$work")
    dest="$base/extended_${name}_$domain"
    if [[ -f "$dest/summary.json" ]]; then run status --out "$dest"; else
      run start --extra "$sealed" --out "$dest"
    fi
    ;;
  *)
    echo 'paired      기존 13건의 32시점에서 두 모델 비교 시작 또는 재개'
    echo 'status      기존 영상 실험 진행 상황'
    echo 'download    AI Hub 훈련 영상과 프레임 라벨 다운로드 후 로컬 검토 시작'
    echo 'review      다운로드한 파일에서 신규 영상 검토 시작 또는 재개'
    echo 'local       검토 완료한 신규 생활도로 영상 확정 및 실험'
    echo 'transfer    검토 완료한 신규 기타 도로 영상 확정 및 별도 실험'
    ;;
esac
