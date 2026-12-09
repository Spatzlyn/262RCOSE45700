# 문혜승님 · 백엔드 마무리

> [12/09 통합 결과와 남은 인계 순서](STATUS_1209.md)를 먼저 확인하세요. 신규 12장 1차 검토, 두 모델 개발 실험, 영상 재추론 및 비교 화면 통합까지 진행했습니다. 아래 일정과 실험 대기 표시는 이전 기록입니다.

목표: 검수 데이터/모델 Run 등록, 새로운 개별 관계 채점의 실제 결과 검증, API 제공 및 Track 2 실영상. 12/7 신규 API 점검·환경 준비, 12/8 Test freeze, 12/9 18시까지 실채점/프론트 공유, 12/10 12시 통합. 개별 채점·가중치·API 및 등록 도구는 이미 코드 작성; 처음부터 재구현하지 않으셔도 됨.

## 0. 시작 위치

- [공동 시작 브랜치](https://github.com/Spatzlyn/262RCOSE45700/tree/release/final-20261210)
- [개별 관계 채점기](https://github.com/Spatzlyn/262RCOSE45700/blob/release/final-20261210/backend/scorer/v11/instances.py)
- [추가 API](https://github.com/Spatzlyn/262RCOSE45700/blob/release/final-20261210/backend/app/instance_api.py)
- [계약](https://github.com/Spatzlyn/262RCOSE45700/blob/release/final-20261210/docs/final/2026-12-06/INSTANCE_CONTRACT.md)
- [검수·Run 등록 도구](https://github.com/Spatzlyn/262RCOSE45700/blob/release/final-20261210/backend/tools/final_track1.py)

기존 AWS Ubuntu SSH. 팀 staging Store의 유일한 쓰기 담당은 혜승님. 운영 API/Store는 변경 전 백업, staging 검증 완료 전 8888 기존 서비스와 worker를 중지하거나 덮어쓰지 않기.

```bash
git clone --single-branch --branch release/final-20261210 https://github.com/Spatzlyn/262RCOSE45700.git ~/team1-backend-1210
cd ~/team1-backend-1210
git switch -c work/backend-final-1210
export FINAL=/data/aihub_71784/final_1210
umask 077
mkdir -p "$FINAL"
mkdir -p "$FINAL/results"
test -d "$FINAL/store" || cp -a backend/store "$FINAL/store"
export BACKEND_STORE="$FINAL/store"
export IMAGE_ROOT=/data/aihub_71784/images
export VIDEO_ROOT=/data/aihub_597/2.Validation
export BOOTSTRAP_B=20
python3 -m unittest -v backend.tests.test_final_instances backend.tests.test_1203_independent_training
```

필요 시 기존 백엔드 CPU venv 사용. 자동 테스트는 데이터/모델 실제 점수가 아닌 synthetic fixture. 원본 운영 Store에 반영하지 않음.

## 1. 신규 채점/API 인수 (12/7)

- [ ] 구현 코드 검토: P의 모든 R1 객체/R2 연결/R3 영역을 동일 종류+IoU≥0.5로 일대일 매칭. TP/FN/FP, near/mid/far/unknown 가중치, F2, 종합 점수, strict pass, 유형/크기/근접도별 recall. 기존 상태·대응 점수와 별개.
- [ ] 단위 테스트에서 2개 중 1개를 놓치면 Fail이고 1/2가 되는지, 가까운 객체 누락이 더 감점되는지, 중복 예측이 FP가 되는지, 형식 실패는 FN, 미검수는 N/A 확인.
- [ ] 12/3 데이터 상태 9장에 대한 기존 테스트 기대값 갱신됨. 기존 Run에서 상태 평가를 그대로 유지하는지 확인.
- [ ] staging API를 별도 tmux 세션에서 실행. 팀 GPU worker는 이 검증에 필요하지 않음.

```bash
python3 -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8890
```

다른 터미널에서 확인:

```bash
curl -fsS http://127.0.0.1:8890/api/health
curl -fsS http://127.0.0.1:8890/api/instances/runs
curl -fsS http://127.0.0.1:8890/api/instances/runs/v11_a_rev6_pilot6
```

과거 Run은 신규 first-response core scope 계약이 없어 excluded/N/A가 정상. 새 화면은 아래 API 사용하도록 연오님에게 알려주기.

| API | 역할 |
|---|---|
| GET /api/instances/runs | Track 1 Run 목록 |
| GET /api/instances/runs/{run_id} | summary, items, 이미지 URL, 관계별 근거 도형 및 TP/FN/FP |
| GET /api/instances/compare?base=…&target=… | 두 Run의 comparison 계약, 종합 점수 차이, 각 측 summary/items |

## 2. 데이터 등록 및 freeze (12/8 18시 이전)

- [ ] 태문님이 items_proposed.jsonl, split_approved.json 위치 전달. 유경님이 references_approved.jsonl, 독립 두 검수 파일 경로 전달. 기존 원본 카탈로그를 통째로 덮어쓰지 않음.

```bash
python3 -m backend.tools.final_track1 catalog \
  --items "$FINAL/selection/items_proposed.jsonl" --split "$FINAL/split_approved.json" --dry-run
python3 -m backend.tools.final_track1 catalog \
  --items "$FINAL/selection/items_proposed.jsonl" --split "$FINAL/split_approved.json"
python3 -m backend.tools.import_references references "$FINAL/references_approved.jsonl" --dry-run
python3 -m backend.tools.import_references references "$FINAL/references_approved.jsonl"
```

각 dry-run 성공했을 때만 다음 실제 명령 실행. 새 Test reference만 등록. 과거 Dev GT/Run은 그대로 유지.

```bash
python3 -m backend.tools.final_track1 freeze \
  --split-version v12-independent-20261210 \
  --review-a "$FINAL/test_review_taemun.jsonl" --review-b "$FINAL/test_review_yookyung.jsonl" --dry-run
python3 -m backend.tools.final_track1 freeze \
  --split-version v12-independent-20261210 \
  --review-a "$FINAL/test_review_taemun.jsonl" --review-b "$FINAL/test_review_yookyung.jsonl"
python3 -m backend.tools.final_track1 manifest \
  --split-version v12-independent-20261210 --scope test --out "$FINAL/test_manifest.json"
```

- [ ] freeze 출력에서 scope=core_relation_instances_only, 세 관계 양성 support, 10~12개 item_ids, hash 확인. full_schema_frozen=false 정상. 기존 /api/datasets/.../freeze의 전체 객체/대응 검수 조건은 완화하지 않기.
- [ ] 경흠님에게 test_manifest.json 경로만 전달. 승인 GT/검수자 원본 등은 전달 금지.

## 3. 모델 실제 Run 채점 (12/9)

- [ ] 경흠님이 test_a/test_b 완료하면 아래 순서로 실행. manifest hash, first response, 전체 요청 수, 기존 Run ID 중복을 등록 도구가 검증.

```bash
python3 -m backend.tools.final_track1 import-run "$FINAL/model/test_a" --dry-run
python3 -m backend.tools.final_track1 import-run "$FINAL/model/test_b" --dry-run
python3 -m backend.tools.final_track1 import-run "$FINAL/model/test_a"
python3 -m backend.tools.final_track1 import-run "$FINAL/model/test_b"
mkdir -p "$FINAL/results"
curl -fsS 'http://127.0.0.1:8890/api/instances/compare?base=final_t1_model_a&target=final_t1_model_b' \
  -o "$FINAL/results/track1_comparison.json"
python3 -c 'import json,os; x=json.load(open(os.environ["FINAL"]+"/results/track1_comparison.json")); print(x["comparable"],x["reasons"],x["score_delta"]); print([(r,x[r]["summary"]["composite_score"]) for r in ("base","target") if x[r]["summary"]])'
```

- [ ] comparable=true 및 동일 분모 확인. false면 reasons에 따라 freeze/manifest/설정/GT 완전성 대조, 실제 결과를 임의 수정하지 않기.
- [ ] 관계별 count 및 가중·비가중 F2, 객체 유형별/근접도/크기별 TP/FN/분모, strict pass를 샘플 검산.
- [ ] 유경님과 연오님에게 두 Run ID, API URL, 비교 JSON 경로 제공. 점수 오차가 없는지 비교 화면에서 확인.

## 4. Track 2 실제 채점 및 미디어 (12/7~9 병행)

- [ ] 태문/유경님 검수 완료본 전달받기. 4개 clip/28개 대상 선택 또는 명시적 미확정. 승인 전 review 도구의 dry-run 확인.

```bash
python3 -m backend.tools.track2_data review "$FINAL/track2_review_approved.jsonl" --dry-run
python3 -m backend.tools.track2_data review "$FINAL/track2_review_approved.jsonl"
python3 -m backend.tools.track2_data import-run final_t2_v2 "$FINAL/model/t2_v2" \
  --label 'Track 2 v2 first response' --model-json "$FINAL/model/t2_v2/run_meta.json"
curl -fsS 'http://127.0.0.1:8890/api/track2/runs/final_t2_v2/report' \
  -o "$FINAL/results/track2_report.json"
```

import-run은 check-only 결과를 거부. 새 v2의 원시 응답·프레임 provenance 자체 확인. 공식 분모는 검수 완료 Positive·단일 대상·관찰 시점 가시·충돌 이전 2초 조건. 28개 요청이 그대로 28개 채점 대상은 아님. 기존 4개 사고 영상은 Dev 진단으로 표현.

- [ ] 실제 decision frame image와 H.264 미디어 준비. 원본 변경 없이 새 Store에만 생성.

```bash
python3 -m backend.tools.prepare_track2_frames --store "$BACKEND_STORE" --video-root "$VIDEO_ROOT"
python3 -m backend.tools.transcode_track2_videos --store "$BACKEND_STORE" --video-root "$VIDEO_ROOT"
curl -fsSI 'http://127.0.0.1:8890/api/track2/videos/bb_1_160630_pedestrian_223_24150'
curl -fsS 'http://127.0.0.1:8890/api/track2/frames/t2_160630_223_24150_f007' -o "$FINAL/results/frame_check.jpg"
```

HEAD가 405이면 Range GET으로 확인:

```bash
curl -sS -D - -H 'Range: bytes=0-1023' \
 'http://127.0.0.1:8890/api/track2/videos/bb_1_160630_pedestrian_223_24150' -o /dev/null
```

프레임 28쌍, 영상 4개 프레임 수/fps/해상도 보존 및 Range 206 확인. 연오님과 실제 seek 확인. 대상 선택 정확도, direct Box mIoU/Acc@0.5, candidate-assisted 및 largest baseline을 분리. 공식 eligible 수와 제외 사유 포함.

## 5. 최종 배포 및 커밋 (12/10)

- [ ] staging 테스트와 프론트 실제 API 연결 완료 전 기존 운영 Store/서비스 유지. 승인 후 운영 백업(기존 Run/환경/비밀은 팀 비공개), PM과 배포 경로 확정. 새 Store를 운영과 바꾸는 것은 최종 승인 후.
- [ ] Dockerfile은 CPU 테스트에 필요한 모듈과 템플릿 복사 수정 완료. 필요 시 팀 서버에서 docker build -t road-vlm-final:1210 -f backend/Dockerfile . 실행, 성공 확인. 운영 포트/컨테이너 변경 전 PM 승인.
- [ ] docs/final/2026-12-06/backend_result.md에 실채점 분모, 두 모델 비교 결과, Track 2 결과, API 확인, 배포/한계 기록. 승인된 요약만 commit.

```bash
git status --short
git add docs/final/2026-12-06/backend_result.md
git diff --cached --stat
git commit -m "Finalize model scoring and API verification"
git push -u origin work/backend-final-1210
```

완료 기준: 두 모델 실제 저장 Run 조회, 동일 평가 범위 비교, 오류 근거 위치·세부 통계 정확, Track 2 검수 및 첫 응답 gate, 미디어 재생, 기존 상태/대응 과거 결과 보존.
