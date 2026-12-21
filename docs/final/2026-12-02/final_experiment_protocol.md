# 최종 실험 실행 계약 (제안, 2026-12-02)

## 핵심 결정

최종 목표: 동일한 독립 Test에서 Base와 QLoRA Tuned를 비교하고, 어느 공간 판단/미래 대상 예측 오류가 줄었는지 설명합니다. 기존 Pilot은 개발 진단이며 최종 일반화 평가가 아닙니다. Track 3는 선택 확장, Track 2 미래 위치 예측은 현재 위치 특정과 별도 과제입니다.

## 데이터 게이트

- Track 1의 기존 12장은 개발·검수 경험이 있는 후보 풀입니다. 기존 Dev 7장과 추가 5장을 자동으로 Test에 배정하지 않습니다. 촬영 그룹이 겹치지 않는 새로운 그룹에서 Train/Dev/Test를 먼저 배정합니다. 원천 파일의 연속 프레임/동일 위치·촬영 그룹, 이미지 해시 중복을 제거합니다.
- 예시 목표 규모: 새로 검수할 Train 30–40장, Dev 10장 내외, 독립 Test 10–20장 이상. 실제 수량은 가용한 독립 그룹 및 P/A/U 분포를 함께 고려해 확정합니다. 6장의 반복 실험을 50장 달성으로 집계하지 않습니다.
- Track 1의 7개 상태가 모두 검수되더라도 객체 목록·근거 ID·대응 및 기타 필수 필드가 미검수라면 완성된 full-schema SFT target으로 쓰지 않습니다. 부분 상태만 학습하려면 loss mask 또는 별도 상태 분류 실험으로 명시하고 full-schema 실험과 구분합니다.
- Track 2: 4개 기존 사고 영상은 Dev 진단용. 별도 사고 그룹에서 충돌 시점과 사고 보행자, 관찰 시점의 후보/박스를 검수하고 비충돌 사례와 2초보다 앞선 시점도 추가합니다. 동일 사고의 절편은 같은 split. 최초 충돌 이후 프레임은 예측 대상에서 제외합니다.
- 기준 정답, split, prompt 전부 버전 고정. Test 정답은 모델 입력 및 prompt 튜닝과 학습에 사용하지 않음.

## 비교 실험

| 실험 | 모델 | 입력·출력 | 목적 |
|---|---|---|---|
| T1 baseline | Gemma 4 E4B IT NF4/BF16 | v1.1 고정 프롬프트, 첫 응답 | 공간 관계 3 + 보조 4, 객체·근거·대응 중 실제 검수 필드 비교 |
| T1 tuned | 동일 Base + QLoRA adapter | T1 baseline과 동일 | 학습 효과 분리. 프롬프트·모델 revision·디코딩은 동일 |
| T2 baseline | Gemma 4 E4B IT NF4/BF16 | v2 프레임 인덱스 직접 입력, 마지막 번호/원본 이미지 두 질의 | TargetAcc, mIoU, Acc@0.5 및 time bin |
| T2 tuned | 동일 Base + 별도 또는 검증된 adapter | T2 baseline과 동일 | 사전에 검수된 학습 데이터 확보 시에만 |
| T2 candidate-assisted | 동일 후보 번호+박스, 위험 선택 후 ID에 매핑 | 후보 정보를 제공하는 별도 조건 | 좌표 생성과 대상 판단의 분리 진단 |
| T2 후보 최대면적·하단·무작위 | 동일 후보 세트 | 동일 ID→Box 맵 | 단순 기준선; assisted 방식과 동일 조건에서 비교 |

### QLoRA 준비

초기 5-step smoke test는 이미 완료했으므로 최종 학습은 독립 Train에 대한 별도 실행입니다. 동일 Gemma revision 및 4-bit NF4/BF16, LoRA adapter만 학습, 이미지/프롬프트 토큰 loss mask, answer token supervision 및 저장/재로딩 검증을 유지합니다. 처음에는 작은 LoRA rank·낮은 학습률·1 epoch의 Dev 검증으로 시작하고, 설정은 Test 전 확정합니다. 실제 adapter 학습이 성공하고 독립 Test 첫 응답이 확보될 때만 최종 수치를 보고합니다.

## GPU 실행 순서

1. Track 2의 후보 입력 manifest는 백엔드 `docs/backend/track2/candidates_for_model.json`을 사용합니다. GT, 충돌 시각, 정답 ID는 전달하지 않습니다.
2. 모델 브랜치에 v2 runner를 적용한 뒤 원본 AWS 영상 경로에서 `--check-only` 실행. 28개 항목에 대해 실제 인덱스·타임스탬프·해상도·후보 검증 기록을 생성합니다. 한 항목이라도 입력 오류면 수정 후 새 경로에서 재검증합니다.
3. 같은 manifest에 `--model-dir`을 전달하여 Base 첫 응답 실행. 처음 생성된 응답·오류를 모두 보존하며 성공 응답만 재수집하지 않습니다. 새로운 Test manifest에서는 같은 프로토콜을 사용합니다.
4. 검수자가 작성한 Track 2 리뷰 JSONL을 `--dry-run`으로 확인 후 승인받아 등록. 기존 응답 수집 방식 Run은 계속 비공식 진단으로 유지.
5. v2 Run에 대해 `backend.tools.track2_data import-run <RUN_ID> <OUT_DIR> --model-json <OUT_DIR>/run_meta.json` 실행. 실제 요청·입력 provenance 일치 여부 검증. 동일 Test에서 Base/Tuned 비교.

## 최종 결과 보고 원칙

- 11/25~26 진단과 새로운 실험을 별도 Run ID로 유지.
- mIoU 0.663은 후보 박스 좌표 연결 방식의 Draft 진단이며 동일 조건 VLM 좌표 재추론 개선이 아닙니다. 이번 재계산에서는 최대 면적 Box 기준선의 candidate-assisted mIoU가 0.855, Acc@0.5가 24/28로 더 높았습니다.
- Track 2 공식 점수는 0이 아닌 N/A입니다. Reviewed 및 최초 응답 조건 충족 이후에만 산출합니다.
- 후보 1개 문항 포함/제외, 영상별 결과, source group 수, 위험 대상 위치·선택 정확도를 분리 보고합니다.
- Polygon 원본 경계의 위상 검사 실패 16개는 원본 좌표 그대로 보존하고 검수 후 수정 버전을 분리합니다. 검수되지 않은 원본 윤곽으로 공식 Polygon 점수를 내지 않습니다.
