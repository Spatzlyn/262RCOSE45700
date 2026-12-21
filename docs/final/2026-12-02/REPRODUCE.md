# 설치·검증·재현 가이드

## 1. 로컬 조회 및 CPU 검증

저장소 루트에서 실행한다. 승인된 데이터 위치와 Python 환경은 실행자 환경에 맞게 지정한다. 기존 Store에 새 실행/정답을 기록하기 전에 별도 복사본을 사용한다.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements-dev.txt -r docs/final/2026-12-02/requirements-qa.txt
python -m pytest -q backend/tests ai_model/track2/test_run_track2_v2.py ai_model/inference/tests/test_package.py
```

검증 기준: 2026-12-02 통합 트리, 67 passed(백엔드 51, runner 12, 추론 패키지 4). Pytest/Starlette 의존성 deprecation warning 2건, 실패 없음.

```bash
export IMAGE_ROOT=/data/aihub_71784/images
export BOOTSTRAP_B=20
# 변경이 필요한 경우 백엔드 Store의 복제본을 만들어 BACKEND_STORE로 지정
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8888
```

`frontend/f3-f5/app.html`을 브라우저에서 열고 API `http://127.0.0.1:8888`에 연결한다. `v11_a_rev6_pilot6` 선택 → F2 리포트 → F3 문항 `pilot_002` → F5 근거를 확인한다. Track 2 탭에서 `t2_pilot28_gemma_base`의 28개 시점·공식 N/A·제외 사유를 확인한다. 원천 사진이 없으면 사진 표시, 실제 영상이 없으면 Track 2 재생은 제한된다.

선택: Playwright와 Chromium을 설치한 로컬 환경에서 `TEST_API_URL=http://127.0.0.1:8888 CHROMIUM_PATH=/path/to/chromium VERIFICATION_JSON=/tmp/team1-browser-check.json node check_final_1202.mjs`로 브라우저 검증을 재현한다. 실제 Pilot002 원천 사진 접근 필요. 결과 [browser_verification.json](browser_verification.json).

## 2. 기존 실험·원천 데이터 재검사(읽기 전용)

```bash
# IMAGE_ROOT/라벨 경로에는 평가용 12장 및 원본 JSON이 모두 있어야 함.
# 아래 --images-root는 12장 이미지를 모은 접근 가능한 로컬 디렉터리.
python -m backend.tools.final_preflight \
  --model-root . --data-root . \
  --images-root /path/to/pilot12_images \
  --labels-root /path/to/authorized_labels \
  --out /path/to/new_audit_output
python -m backend.tools.polygon_topology_check \
  /path/to/new_audit_output/source_polygon_index.jsonl \
  /path/to/new_audit_output/polygon_topology_check.csv
```

`--out`은 존재하지 않는 새 경로. 결과의 원천 Polygon 좌표와 전체 topology reason은 팀 내부에서만 보관. 현재 공개한 결과는 검증 합계와 오류 객체 및 오류 유형이다. 원본 JSON을 수정하지 않는다.

## 3. Track 2 신규 실험 (GPU 담당)

실제 승인된 영상 및 모델 snapshot이 있는 환경에서만 실행한다. 모델 환경은 [기존 모델 inference README](../../../ai_model/inference/README_ko.md)의 라이브러리/가중치 의존성 및 QA av 패키지를 갖춘다.

```bash
python ai_model/track2/run_track2_v2.py \
  --candidates-json docs/backend/track2/candidates_for_model.json \
  --video-root /data/aihub_597/2.Validation \
  --out /path/to/t2_v2_input_check --check-only
```

모든 input record의 프레임/해상도 검증이 통과할 때만 새 경로에 실제 추론. 정답은 전달하지 않는다.

```bash
python ai_model/track2/run_track2_v2.py \
  --candidates-json docs/backend/track2/candidates_for_model.json \
  --video-root /data/aihub_597/2.Validation \
  --out /path/to/t2_v2_base \
  --model-dir /path/to/Gemma_snapshot
```

독립 Train에서 학습한 adapter가 있을 때만 동일 조건에 `--adapter-dir`을 추가하여 다른 out에서 Tuned를 실행한다. 실제 모델 입력 프레임과 첫 응답 보관을 확인한다. 기존 저장 결과는 새 실행 결과가 아니다.

## 4. 참조 정답 및 신규 Run 등록 (백엔드 담당)

데이터 담당·PM이 [4개 영상 검수 양식](track2_clip_review_TEMPLATE.jsonl)에서 최초 충돌, 대상, 예외 및 검수자를 기록한다. 빈 양식을 승인하지 않는다. 원본 Store를 백업하고 별도의 `BACKEND_STORE` 복제본을 지정 후 실행한다.

```bash
python -m backend.tools.track2_data review /path/to/completed_clip_reviews.jsonl --dry-run
# 검수 승인 및 dry-run 결과 확인 후에만 복제본에 적용
python -m backend.tools.track2_data review /path/to/completed_clip_reviews.jsonl
python -m backend.tools.track2_data import-run t2_v2_base_new /path/to/t2_v2_base \
  --label 'Track 2 v2 Base' --model-json /path/to/t2_v2_base/run_meta.json
```

새 Run의 채점 게이트와 실제 분모 확인. 데이터 검수 완료 여부 및 최초 응답 기록은 서로 다른 조건이다. [최종 실험 계획](final_experiment_protocol.md)으로 독립 Test 평가 절차를 확인한다.
