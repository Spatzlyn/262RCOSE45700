# 백엔드 결과 · 문혜승 (2026-12-10)

기준 코드 `release/final-20261210@80f2c2c` + 이 브랜치(`work/backend-final-1210`)의 배포 스크립트·`.dockerignore` 수정. 운영 접속 정보는 팀 내부 자료로 관리한다.

## 1. 서버 반영

| 단계 | 결과 |
|---|---|
| staging | 운영 Store 복제본 `final_1210/store_staging_1210`에 릴리스 추가분과 Track 2 reviewed20을 합치고, 릴리스 이미지로 `127.0.0.1:8890`에서 검증 (`backend/deploy/stage_final_1210.sh`) |
| 운영 백업 | `/data/backend-store-backup-20261210T053414Z.tar.gz`, 이전 코드 `~/backend/262_prev_20261210T053414Z` |
| 운영 반영 | staging Store를 운영 Store에 추가·갱신(삭제 없음), 릴리스 코드로 8888 재빌드 (`backend/deploy/deploy_final_1210.sh`). 빌드 중 테스트 63 passed / 1 skipped |
| 기존 Run 보존 | Track 1 Run 9개 모두 반영 전후 result hash 동일 (staging 대조 + 운영 대조 두 번) |
| 운영 설정 | 쓰기·워커 키 유지, API `restart: always`, GPU 워커 재시작 |
| 미디어 | Track 2 영상 11개 H.264 사본(프레임 150·15 fps·해상도 보존), 판단 시점 프레임 42쌍. Range 206 확인 |

추가된 API: `GET /api/instances/runs`, `/api/instances/runs/{run_id}`, `/api/instances/compare?base=&target=`. 기존 Run은 개별 관계 채점 범위(freeze된 Test)가 없어 개별 점수 N/A가 정상이며, compare는 `comparable=false`와 사유를 반환한다.

수정: 릴리스 Dockerfile이 `ai_model/track1/*.py`, `data_v11/*_template.html`을 복사하는데 기존 `.dockerignore`가 `backend/` 외를 제외해 빌드가 실패하므로 해당 경로만 허용했다.

## 2. Track 1

### 공식 독립 Test 비교: 미산출

| 조건 | 상태 |
|---|---|
| 독립 검토 원본 2개 (`test_review_taemun.jsonl`, `test_review_yookyung.jsonl`) | 있음 |
| 합의 상태 (`consensus_proposal.jsonl`, sha256 `c9ae9321…`) | 있음. R1–R3 상태 36개 PM 승인 (12/09) |
| 개별 근거 승인 (`decisions.jsonl`, `references_approved.jsonl`) | **없음** |
| core instance Test freeze, 입력 manifest | **없음** (위 승인본 필요) |
| 정식 Test 실행 `model/test_a`, `model/test_b` | **없음** |

그래서 `final_track1 freeze` → `import-run` → `/api/instances/compare` 공식 경로는 실행하지 않았고, 진단 결과를 정식 Store에 등록하지 않았다.

### 진단 (PM 승인 상태 기준, 공식 아님)

`model/kakao_diag_a` (Gemma 4 E4B) · `model/kakao_diag_b` (Gemma 3 4B), 신규 12장, 동일 프롬프트·디코딩·NF4, 첫 응답. `backend.tools.kakao_diagnostic report`를 임시 폴더에서 다시 실행해 기존 `diagnostic_report/comparison.md`·`details.json`과 **바이트 단위로 동일**함을 확인했다.

| 항목 | A Gemma 4 E4B | B Gemma 3 4B |
|---|---:|---:|
| 첫 응답 유효 | 5/12 | 0/12 |
| R1 상태 | 5/12 | 0/12 |
| R2 상태 | 5/12 | 0/12 |
| R3 상태 | 2/12 | 0/12 |
| 전체 상태 | 12/36 | 0/36 |
| 기준선 "항상 P" | 29/36 | 29/36 |

응답 실패를 분모에 포함한다. 두 모델 모두 "항상 P" 기준선보다 낮다. 객체 일치는 검토안 대비 잠정값이며 개별 근거 승인 전이라 점수로 쓰지 않는다.

기존 Dev 결과(`v11_a_rev6_pilot6`, 6장 7개 판정 23/42)는 그대로 유지된다.

### 12/10 갱신 · 합의 GT로 부분 평가 (봉인 없음, PM 결정)

유경님·태문님 합의 GT `polygon12-v5-consensus-20261210`(암호화 묶음, sha256 확인)을 운영 서버에 등록했다. 12장 모두 채점기 검증 통과. R1 보류 3장(04·10·11, 접지 불확실)과 02의 R2(U) 때문에 freeze는 하지 않고 부분 평가로 진행한다.

- 카탈로그: 신규 12장 추가 (`tools/register_test12_partial.py`, 사진 hash 재확인)
- 정답: `import_references` dry-run 12/12 통과 후 등록 (Reviewed 12)
- Run: `kakao_diag_a`, `kakao_diag_b`를 첫 응답 그대로 `scope=diagnostic`, `official=false`로 등록
- API: `/api/instances/runs/{run}`이 diagnostic Run을 `partial_diagnostic`으로 채점해 표시, `/api/instances/compare`는 양쪽 결과와 함께 `comparable=false`·사유 반환
- 위치 채점 범위: R1 9장(객체 44) · R2 11장(17) · R3 12장(12)

| 부분 평가 (공식 아님) | Gemma 4 E4B | Gemma 3 4B |
|---|---|---|
| 첫 응답 유효 | 5/12 | 0/12 |
| 상태 판정 | 12/36 | 0/36 |
| R1 점유 객체 TP / FN / FP | 1 / 43 / 11 | 0 / 44 / 0 |
| R2 연결부 TP / FN / FP | 0 / 17 / 7 | 0 / 17 / 0 |
| R3 가림 TP / FN / FP | 0 / 12 / 0 | 0 / 12 / 0 |
| 종합 점수 | N/A (`incomplete_instance_review`) | N/A |

등록 전 백업 `/data/backend-store-backup-20261210T092130Z.tar.gz`. 기존 Run result hash 변화 없음.

## 3. Track 2 · `expansion20` (공식)

검토 정답 `t2-review-31434e9a7b55` (8개 영상·20개 판단 시점, 모두 Reviewed), 첫 응답 Run. 운영 API에서 계산한 값이 PM `metrics20.json`과 일치한다. result_hash `c518c4a4…`.

| 지표 | 값 |
|---|---|
| 분모 | 20 (Positive, 단일·가시 대상, 충돌 전 2초 이내), 영상 8개 |
| 형식 | 선택 유효 19/20, 위치 유효 16/20 (실패도 분모 포함) |
| 대상 선택 TargetAcc | **15/20 (75%)**, 영상 단위 bootstrap 95% [0.62, 0.94] |
| 직접 위치 mIoU · Acc@0.5 | 0.0004 · **0/20** |
| 기준선 | 가장 아래 Box 20/20, 가장 큰 Box 19/20, 무작위 기대값 10.5/20 |

| 충돌까지 τ | (0,0.5] | (0.5,1] | (1,1.5] | (1.5,2] |
|---|---|---|---|---|
| 선택 정답 | 5/7 | 4/4 | 3/5 | 3/4 |

영상별 선택: 160630 3/6 · 160908 1/1 · 170111 2/2 · 170913 2/2 · 190319 2/3 · 190407 1/1 · 191214 2/3 · 200709 2/2.

해석: 이 표본은 "가장 아래 Box"가 항상 정답이라 선택 정확도만으로 시간 이해를 주장할 수 없다. 직접 위치는 0/20이다.

기존 `t2_pilot28_gemma_base`(4개 영상 28시점)는 여러 시도에서 모은 응답이라 공식 채점 대상이 아니다(`non_first_response_policy`). 160630 6건은 검토 정답으로 바뀌었고 나머지 22건은 Draft로 남아 있다.

## 4. 한계

- Track 1 공식 비교는 개별 근거 승인·freeze·정식 Test 실행 후에만 가능하다.
- Track 2는 8개 사고 영상의 개발 진단 규모다. 같은 사건의 연속 시점이 포함된다.
- 운영 API 주소·키는 공개 브랜치에 기록하지 않는다.
