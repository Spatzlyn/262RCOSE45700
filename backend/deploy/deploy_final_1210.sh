#!/usr/bin/env bash
# Promote the verified 12/10 staging store + release code to production (port 8888).
#   bash backend/deploy/deploy_final_1210.sh <scorer_commit>
# Backs up /data/backend-store first, copies staging files in (no deletes), rebuilds the API and
# checks that every existing Track 1 run keeps the same result hash.
set -euo pipefail
NEW=~/team1-backend-1210
OLD=~/backend/262
STG=/data/aihub_71784/final_1210/store_staging_1210
STORE=/data/backend-store
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
SC=${1:?scorer commit}
mkdir -p ~/deploy_logs

echo "== 1. snapshot of current production result hashes"
python3 - > ~/deploy_logs/hashes_before_$STAMP.txt <<'EOF'
import json, urllib.request
g = lambda p: json.load(urllib.request.urlopen("http://127.0.0.1:8888" + p, timeout=300))
for r in g("/api/runs")["runs"]:
    print(r["run_id"], g(f"/api/runs/{r['run_id']}/report")["versions"]["result_hash"])
EOF
wc -l < ~/deploy_logs/hashes_before_$STAMP.txt

echo "== 2. stop writers, back up production store"
sudo systemctl stop road-vlm-worker
(cd "$OLD/backend" && sudo docker compose stop api)
sudo tar -C /data -czf /data/backend-store-backup-$STAMP.tar.gz backend-store
ls -la /data/backend-store-backup-$STAMP.tar.gz

echo "== 3. copy verified staging store into production (adds and updates, deletes nothing)"
sudo rsync -a --exclude results/ --exclude track2/results/ --exclude cache/ "$STG"/ "$STORE"/
sudo chown -R 1000:1000 "$STORE"

echo "== 4. switch code (keep .env), rebuild API, restart worker"
cp "$OLD/backend/.env" "$NEW/backend/.env" && chmod 600 "$NEW/backend/.env"
mv "$OLD" "${OLD}_prev_$STAMP"
cp -a "$NEW" "$OLD"
(cd "$OLD/backend" && sudo SCORER_COMMIT="$SC" docker compose up -d --build) > ~/deploy_logs/compose_$STAMP.log 2>&1 || { tail -40 ~/deploy_logs/compose_$STAMP.log; exit 1; }
grep -E "passed|failed" ~/deploy_logs/compose_$STAMP.log | tail -1 || true
sudo systemctl start road-vlm-worker
for i in $(seq 1 30); do curl -sf localhost:8888/api/health >/dev/null && break; sleep 2; done

echo "== 5. verify"
while read -r r h; do
  now=$(curl -sf "localhost:8888/api/runs/$r/report" | python3 -c "import json,sys;print(json.load(sys.stdin)['versions']['result_hash'])")
  [ "$now" = "$h" ] && echo "same    $r" || echo "CHANGED $r ($h -> $now)"
done < ~/deploy_logs/hashes_before_$STAMP.txt
curl -sf localhost:8888/api/health; echo
sudo docker inspect -f "restart={{.HostConfig.RestartPolicy.Name}}" road-vlm-api
systemctl is-active road-vlm-worker
echo "backup: /data/backend-store-backup-$STAMP.tar.gz   previous code: ${OLD}_prev_$STAMP"
