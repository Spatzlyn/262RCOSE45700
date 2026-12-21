#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
B=/data/aihub_71784/final_1210
if tmux has-session -t '=backup1211' 2>/dev/null; then echo 'Backup already running'; exit 0; fi
if command -v docker >/dev/null; then
 actual=$(docker inspect -f '{{range .Mounts}}{{if eq .Destination "/app/backend/store"}}{{.Source}}{{end}}{{end}}' road-vlm-api 2>/dev/null || true)
 if [[ -n "$actual" ]]; then export TEAM1_STORE="$actual"; fi
fi
echo "Store: ${TEAM1_STORE:-/data/backend-store}"
df -h "$B"
W=$(mktemp -d "$B/backup_XXXXXX")
ln -sfnT "$W" "$B/backup_latest_1211"
echo START > "$W/STATUS.txt"
tmux new-session -d -s backup1211 -c "$PWD" -e "TEAM1_STORE=${TEAM1_STORE:-/data/backend-store}" "python3 -u submission/backup/backup.py '$W' >'$W/backup.log' 2>&1 || echo FAILED >'$W/STATUS.txt'"
echo "$W"
echo "tail -f $W/backup.log"
