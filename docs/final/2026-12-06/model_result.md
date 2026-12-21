# 사전학습 VLM 비교 및 Track 2 v2 실행 기록

2026-12-08 중간 기록 · 하경흠 (AI/모델)

12월 8일 20:28 KST 기준으로 두 모델의 Dev 실험 3회와 Track 2 재추론을 완료했다. 독립 Test용 입력 명세가 발행되기를 기다리고 있다. 아래 경로의 `$FINAL`은 팀 AWS의 `/data/aihub_71784/final_1210`이다.

팀 AWS의 NVIDIA A10G에서 두 모델의 Dev 실험과 Track 2 v2 추론을 진행했다. 실험 환경은 Python 3.11.18, PyTorch 2.6.0+cu124, Transformers 5.23.0이다. 기존 GPU 환경을 유지하고 Track 1 입력 검사에 필요한 SciPy와 jsonschema는 별도 디렉터리에 설치했다.

## Track 1 모델 및 Dev 입력

| 항목 | 확인 결과 |
|---|---|
| 코드 | `release/final-20261210`의 `eb9b881a9fdf90daaa1311d17c463550a0069448` |
| Model A | `google/gemma-4-E4B-it`, revision `4ecc2ba63bcac23ba4a767fc87025b1450f84c9c`. 로컬 및 AWS 사본 모두 8개 파일의 크기와 SHA-256이 기준과 일치한다. |
| Model B | `google/gemma-3-4b-it`, revision `093f9f388b31de276ce2de164bdc2081324b9767`. 팀 AWS의 비공개 디렉터리에서 14개 파일의 크기와 공식 해시를 확인했다. 검증 결과는 `$FINAL/model/verify_b.json`에 있다. |
| Dev 입력 | `v11-pilot-dev-20261203`, `pilot_002`, `pilot_003`, `pilot_005`. 공식 runner의 입력 검사 결과 3/3, `gpu_executed=false` |
| Dev manifest SHA-256 | `1232ea450a81f98dce6a267943929001c3488842617514197e4b02cf418774d1` (runner 계산값) |
| 프롬프트 및 스키마 | `prompt_v11_a`, `1.1-review`. 시스템 해시 `c6990a7a4a3e073b2cbe9c0be3cb9dafd2298a8c13370507cb4ea8ca83579258`, 과제 해시 `1776e8e4da64dac320585a99a94a8a0955c57176e152035c461dbe0ee878c03f`, 개별 근거 지시문 해시 `5207ad4e6618b932b12f461e2a4c0e3b0f40f08157403f6052d2de5707f9059a` |
| Dev 공통 조건 | NVIDIA A10G, NF4, BF16 연산, seed 42, greedy, 최대 4,096개 생성 토큰, 300초 제한. |

## Track 1 Dev 결과

### Dev에서 확인한 Model A의 최초 응답

3건 모두 생성 상태 `ok`, `attempt=1`이며 JSON 객체로 읽혔다. `backend.scorer.v11.contract.validate`의 구조 및 근거 일관성 검사를 모두 통과한 응답은 0/3이다. GT 대조 점수는 아직 없다.

| 샘플 | 생성 시간(초) | 생성 토큰 | 최초 응답에서 확인한 오류 |
|---|---:|---:|---|
| pilot_002 | 97.928 | 1,086 | 모델이 진행 공간 안에 obj_001과 obj_002를 선언했으나 R1에는 obj_002만 인용했다. |
| pilot_003 | 154.903 | 1,726 | context, actions, unknowns를 track1 안이 아니라 최상위에 넣었다. 필수 최상위 track2와 track3도 누락했다. |
| pilot_005 | 100.939 | 1,127 | connection_actor=P에 연결 영역 region_001을 인용했지만 행위자의 object_ids를 빈 배열로 출력했다. |

생성 시간 합계는 353.770초다. 같은 GPU와 비슷한 출력 길이를 가정하면 Model A 단독으로 Test 10~12장 생성에 약 20~24분이 예상된다. 모델 로딩, Model B, Track 2, 채점에 필요한 시간은 별도다. 서버 증거 경로는 `$FINAL/model/dev_a`다.

### 공통 프롬프트 선택

프롬프트 세 가지에 대해 같은 Dev 3장을 두 모델에 각각 한 번씩 입력했다. 총 18건에서 최초 응답, 이미지 해시와 실제 실행 기록을 확인했다. 아래 수치는 JSON 구조와 근거 참조 규칙을 모두 통과한 응답 수다. 정답과 대조한 인식 정확도는 아직 산출하지 않았다.

| 프롬프트 | Gemma 4 E4B IT | Gemma 3 4B IT |
|---|---|---|
| 배포 기본판 | 0/3 | 0/3 |
| 세 가지 출력 전 점검 추가 (`selfcheck01`) | 2/3 (003, 005) | 0/3 |
| 과거 rev6 시스템 지시문을 적용한 후보 (`rev6align01`) | 1/3 (002) | 0/3 |

rev6 후보는 과거 시스템 지시문을 사용하되 lateral_occlusion과 bottleneck의 허용 상태를 P/A/U로 명시하고 JSON 스키마 표제의 위치를 바로잡았다. 배포판의 과제, 개별 사례 열거 지시, 스키마와 생성 조건은 두 모델에서 동일했다. 이번 실험에서 과거 여섯 장의 예측을 재사용하지 않았다.

| Dev 샘플 | Gemma 4의 rev6 후보 결과 | Gemma 3의 rev6 후보 결과 |
|---|---|---|
| 002 | R1=P를 유지하며 obj_001, obj_002를 모두 인용해 통과했다. 직전 판정과 비교하면 R2는 P에서 A로, R3는 A에서 P로 바뀌었다. | 코드 펜스로 최초 형식 실패. 펜스를 제외한 진단에서도 bottleneck 및 context, actions, unknowns의 계층이 어긋났다. |
| 003 | 직전 버전에서 통과했던 샘플이다. 후보 버전은 첫 번째 영역의 필수 키 polygon_xy_norm을 누락했다. | 최초 응답에 코드 펜스가 있다. 내부에서도 bottleneck이 relations 안에 있고 track1의 필수 필드가 빠졌다. |
| 005 | connection_actor=P와 영역 두 개를 출력했지만 object_ids가 비어 실패했다. 직전 버전은 P를 유지하면서 객체 ID를 기재해 통과했다. | 코드 펜스로 실패했다. 내부에서도 location에 허용되지 않은 roadside를 사용했고 필드 계층 오류가 있었다. |

**독립 Test에는 두 모델 모두 selfcheck01을 사용한다.** 후보가 002의 근거 누락을 해소했으나 003·005의 기존 통과를 유지하지 못했고 Gemma 3의 첫 응답 형식도 개선하지 못했다. 선택 기준은 Dev에서의 형식·근거 일관성이다. 허용된 구조를 출력한 경우에도 개별 판정의 정확성은 추후 GT로 확인해야 한다.

선택한 설정의 시스템 해시는 위 표의 `c6990a7a…`이며, 실제 추가 지시문 SHA-256은 `cde2e3f4b41b3f3fd4ab2b6930c596e7ab4a33503557383a12cedfc24e5434c9`이다. 서버의 `$FINAL/model/dev_{a,b}_selfcheck01/run.json`에 각각 기록되어 있다. 마지막 대조의 두 Run은 `final_dev_a_rev6align01` 및 `final_dev_b_rev6align01`이다. 선택된 버전의 모델별 생성 시간 합계는 3장 기준 A 323.834초, B 215.016초다. 출력 길이가 비슷하면 Test 10~12장을 두 모델에 순차 실행할 때 순수 생성 시간은 약 30~36분이며, 모델 로딩·검증·채점 시간은 별도다.

## 독립 Test 진행 상태

두 모델에 적용할 지시문 전체, 해시 및 생성 조건은 `$FINAL/model/track1_final_prompt_choice.json`에 저장했다. 12월 8일 20:28 KST 확인 시 `$FINAL/test_manifest.json`은 발행 전이며 두 모델의 공식 Test 결과는 0건이다.

고정된 입력 전용 manifest를 받은 뒤 두 모델을 순차 실행한다. 예정 출력 경로는 `$FINAL/model/test_a`, `$FINAL/model/test_b`이다. 각 모델의 실행 시간, 최초 응답 정상·실패 건수, 개별 근거 누락 및 위치 오류, 관계별 점수와 취약 사례는 실측 전이므로 미집계다.

## Track 2 v2

공유 후보 목록에서 고유 판단 시점 28개를 확인했다. 영상별 건수는 160630 16개, 180227 7개, 181002 3개, 190430 2개다. AWS 원본 영상에서 공식 입력 검사 결과 28/28이 `input_verified`였다. 결과는 `$FINAL/model/t2_check/input_summary.json`에 기록했다. 후보 선택과 관찰 시점의 위치 특정 결과를 각각 기록한다.

결과 디렉터리 `$FINAL/model/t2_v2`에 최초 선택 응답 28개와 위치 응답 28개가 있다. 후보 ID 검사 28/28, 위치 출력 검사 23/28을 통과했다. 160630 영상의 f021, f028, f036, f046, f138에서 위치 출력 검사를 통과하지 못했다. 이 수치는 출력 형식과 허용값 검사 결과다. 정답 대상 선택 정확도와 Box IoU는 후속 채점에서 확인한다.
