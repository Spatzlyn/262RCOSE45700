# Track 1 개별 관계 평가 계약 (1.2-instance-box-20261206)

## 범위

기존 `1.1-review` 예측 스키마 및 R1~R3 의미, 대응 정책은 그대로 사용. 신규 점수는 개별 관계만을 위한 추가 평가이며 기존 v1.1 종합/대응 점수를 변경하지 않는다. full-schema freeze를 완화하지 않고 별도 `*.instances.freeze.json` 및 `core_relation_instances_only` 평가 범위를 사용.

| 관계 | 정답 instance의 기준 | 예측 매칭 기준 |
|---|---|---|
| R1 경로 점유 | 실제 보이는 발·바퀴 접지 등으로 D 점유가 확인된 actor/obstacle 각각 | P 관계 참조 object_id, 동일 객체 class, Box IoU ≥ 0.5 |
| R2 연결부 | 진행 영역과 연결되는 물리적으로 구분된 실제 연결 경계 각각 | P 관계 참조 region_id, connection, Box IoU ≥ 0.5 |
| R3 시야 가림 | 판단에 필요한 관찰 가능한 물리적 차단 단서 각각. 전방/측방 구분, 중복된 단서는 동일 단위로 정리 | P 관계 참조 region_id, 동일 region type, Box IoU ≥ 0.5 |

R3는 보이지 않는 공간의 실제 윤곽을 발명하지 않는다. 가림 대상과 가림을 만드는 객체를 구분한다; R3 유형별 분석은 가림 발생 객체의 사람이 검수한 유형을 기준으로 한다. 근거 geometry를 정확히 설명할 수 없는 경우 억지 Box/Polygon을 추가하지 않고 평가 대상 여부를 PM과 결정한다.

### 검수/좌표

- 상태 P=있음, A=없음, U=불확실. A는 정답 instance 0개. U는 상태 정답에는 포함하되 instance 평가 제외. 미검수는 U가 아님.
- 상태만 Reviewed인 기존 9장 63개는 instance GT가 아니다. `instance_reviewed_fields`는 두 독립 인적 검수 및 합의로 양성 전체와 음성을 확인한 P/A 관계만 승인.
- R1에는 점유 객체 전체, R2에는 실제 연결부 전체, R3에는 전방·측방 근거의 합집합. 하나의 정답에 여러 가능한 대체 geometry가 있는 경우 해당 instance 승인을 보류.
- 정답 geometry는 사람이 확인한 보이는 영역의 정규화 xyxy Box. Polygon은 수동 검수/위상 확인 이후 `polygon_reviewed=true`일 때 표시. 현재 모델 출력은 Box 중심이므로 **본 점수는 Box IoU**. Polygon을 Box로 대체해서 Polygon IoU라고 표시하지 않는다. 별도의 Polygon 평가를 추가하려면 GT와 모델 양쪽에 검수 가능한 Polygon이 필요.
- 접지 y: 검수자가 이미지상의 실제 보이는 접지점을 클릭한 정규화 y만 사용; 상단 0, 하단 1. 접지 불명/구조물 등 비교 불가 시 null. 실제 거리(m), 위험 확률 아님.

## 채점

동일 관계/객체 class 또는 region type에서 IoU가 0.5 이상인 조합을 최대 개수 우선, IoU 합 다음으로 일대일 매칭한다(Hungarian). 예측 ID의 문자열이 같을 필요 없음. 하나의 예측이 여러 정답을 통과시킬 수 없음. TP=일치, FN=정답 누락, FP=미일치 예측. 형식 오류/Timeout/응답 없음은 요청에서 제외하지 않으며, 검수 양성은 전부 FN, 상태는 실패. U의 근거를 definite P 예측으로 세지 않는다.

| 이미지상 근접도 | y 범위 | GT TP/FN 가중치 |
|---|---|---:|
| near | y ≥ 0.75 | 2.0 |
| mid | 0.5 ≤ y < 0.75 | 1.5 |
| far | y < 0.5 | 1.0 |
| unknown | 접지 확인 불가 | 1.0 |

FP 가중치 1.0. 임의로 보정하지 않으며, 테스트 전에 고정. 픽셀 크기는 정규화 Box 면적 비율 small < 0.01, medium < 0.05, large ≥ 0.05로 성능 분리. 원근/경사/물체 크기에 영향을 받는 탐색적 proxy라 실제 안전 가중치로 해석하지 않음.

- Recall = TP/(TP+FN), Precision = TP/(TP+FP); 분모 0이면 N/A.
- F2 = 5TP/(5TP+4FN+FP). 가중 F2는 TP와 FN의 개별 가중치 합을 사용. 누락은 같은 가중치의 오검출보다 더 큰 영향을 줌. 분모 0은 N/A.
- Strict Pass: 3개 핵심 관계 모두 P/A로 instance 검수 완료, 형식 정상, 상태 전부 맞고 FN/FP 모두 0. U/미검수는 N/A. 대응 Pass와 분리.
- 종합 점수 = 100 × (0.5 × 전체 핵심 상태 정확도 + 0.5 × R1/R2/R3 가중 F2의 매크로 평균). 모든 요청의 3개 핵심 상태 검수, 모든 definite 관계의 exhaustive instance 승인, 3개 관계 모두 최소 1개 양성 instance가 있어야 산출. 부족한 구성요소를 0점 또는 임의 재가중하지 않음.
- 유형별/근접도별/크기별 지표는 GT 양성에 대한 Recall과 분모·TP·FN을 함께 표시. R3 예측에 특정 가림 객체와 region의 명시적 연결이 없는 경우 FP를 특정 객체 유형에 억지 할당하지 않음.

## 실험 및 인수 기준

- 독립 Test: 기존 12장 모두 Dev 유지. 새 parent recording 그룹에서 한 장씩 선별; 사진 해시·촬영 경로 중복 추가 확인. PM/data가 모델 출력 보기 전에 목록/검수 고정.
- `final_track1 freeze`는 두 독립 검수본, 승인 reference hash, 카탈로그 해시 및 split hash를 확인. 전체 v1.1 schema의 train/test freeze와 별개.
- `run_final_comparison`: 동일 manifest, 고정 프롬프트+instance 지시, seed, greedy decoding, token/time 제한, 양자화. 모델별 실제 template/model revision 기록. 최초 응답만 유지. 합의 GT를 모델 담당자에게 주지 않음.
- 비교 API: 두 Run이 동일 freeze, 동일 입력 manifest, prompt, decoding, quantization, 다른 모델 체크포인트일 때만 공식 범위 비교. 두 작은 표본의 결과로 전체 도로·모델군 성능을 일반화하지 않음.
- Track 2: 기존 4개 영상/28개 문항은 Dev; event/target review 및 최초 응답 gate 충족 문항만 실제 채점. 관찰 시점 대상 특정이지 미래 위치 예측이나 실제 운전 제어 아님.
