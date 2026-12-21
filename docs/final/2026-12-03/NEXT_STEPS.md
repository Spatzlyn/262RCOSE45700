# 12/03 후속 작업 · 독립 평가 및 학습 준비

12/02 통합 결과와 12/03 기술 명세는 당시의 스냅샷으로 보존한다. 아래는 그 이후의 변경이다.

## 1. 실제 변경과 미완료 경계

| 작업 | 12/03 진행 | 남은 작업/담당 |
|---|---|---|
| 기존 추가 3장 | 태문 검토본을 따르기로 한 PM 결정에 따라 상태 판정 21개 등록. 전체 9장 63개 승인 상태. 참조 버전과 원본 해시 보존 | 9장의 객체·속성·근거 및 대응 검수는 별도 필요. 추가 3장은 모델 추론 없음 |
| 남은 후보 3장 | 독립 빈 양식 및 사진 검토 도구 준비 | 태문 독립 작성 → PM 대조 → 합의 필드 등록 |
| Dev 분리 | 기존 12장 전부 Dev의 새 split으로 등록. 기존 split 보존. 자동 source group 누수 검사 통과 | Train/Test는 아직 0. 신규 원본에서 독립 그룹 선정·검수 |
| 신규 데이터 | 원천 JSON의 실제 촬영 경로에서 그룹을 추출하는 도구 구현. 부모 촬영 timestamp 기준 세그먼트·K/V 교차 분리 방지, 원본 해시 대조, 빈 작업 양식 출력 | AWS에서 실제 후보 추출·분포/근접 장면 검토·split 승인·정답 작성 |
| QLoRA | 완전 검수 Train 전용 SFT 변환, NF4/BF16 Gemma 4 학습·adapter 저장/리로드 코드 작성, CPU 단위 테스트 통과 | 실제 Gemma 템플릿 및 CUDA/PEFT 호환 검증 → GPU 학습 → backend adapter 연결 → 독립 Test 평가. 실제 학습은 미실행 |
| Track 2 | 기존 28건과 v2 runner 보존 | 태문 영상 검수, 경흠 실제 프레임 재추론, 혜승 채점, 연오 실제 영상 재생 |

추가 3장 `1.1-pilot3-reviewed-20261203`은 상태 판정만 승인된다. `objects_reviewed=false`, `actions_reviewed=false`, `evidence_reviewed_fields=[]`, `attributes_reviewed_fields=[]`. 독립 새로운 사람 검수 기록은 생성하지 않았다. 6장 모델 Run의 과거 점수 23/42 변경 없음; 63개는 정답 필드 수이지 모델 점수 분모가 아니다.

## 2. 태문님·유경님: 데이터 작업

서버에서 본 통합 브랜치의 작업 디렉터리로 이동한 뒤 실행한다. 실제 AWS 원천 디렉터리만 사용하고 HTML·원본·검수 답안은 팀 서버의 승인된 저장 위치에 한정한다.

```bash
# 승인 상태/버전 사전 검사. 저장소에는 이미 등록되어 있음.
python -m backend.tools.register_pilot3_approval

# 미검수 후보 3장의 빈 검수용 HTML (원본 포함, GitHub 공개 금지)
python -m backend.tools.build_blind_viewer \
  --images /data/aihub_71784/images \
  --requests data_v11/independent_blind_remaining3.jsonl \
  --out /data/aihub_71784/remaining3_blind.html

# 새 촬영 원천 그룹에서 Train 30·별도 Dev 10·Test 10 후보 추출 (예시 할당)
# 목표 수량은 실제 촬영 그룹 및 수작업 가능량에 따라 조정
python -m backend.tools.prepare_independent_track1 \
  --images-root /data/aihub_71784/images \
  --labels-root /data/aihub_71784/labels \
  --train-groups 30 --dev-groups 10 --test-groups 10 --seed 42 \
  --version v11-independent-20261203 \
  --out /data/aihub_71784/independent_20261203
```

출력 `report.json`에서 수량과 제외 사유 확인 → `items_proposed.jsonl`과 `split_proposed.json`에서 시간·날씨·도로·촬영 그룹 분포 확인 → 근접 장면/경로 중복 검사 → PM과 수량·분할 확정 → 기존 카탈로그의 synthetic 예시는 보존하고 신규 real 항목을 병합. 제안 파일을 그대로 backend 기존 카탈로그에 덮어쓰지 않는다. 승인된 새 분할에만 `status: approved`를 기록한다. Train/Dev/Test별 빈 양식으로 라벨링을 시작하며 Test 정답은 모델 담당에게 제공하지 않는다.

신규 그룹 수가 부족하면 명령은 실패하고 분할을 만들지 않는다. 원천 JSON과 PNG 이름/크기 대응이 불명확하거나 녹화 그룹을 파싱하지 못한 경우 제외 목록에 남긴다. 해시는 선택 사진과 기존 후보까지 대조하며 근접 이미지/공간 중복 자체를 검증하지 않는다. 분포와 경로 독립성은 추가 인수 조건이다.

## 3. 경흠님: 학습 준비 및 실행

실제 정답 작성 완료 후에만 아래 실행. `prepare_sft`는 부분 GT, Test/Dev 혼입 및 부모 촬영 그룹 누수를 차단한다. 전체 v1.1 정답 객체·영역·속성·근거·명시적 검수된 `actions`까지 원천 Reference에 있어야 생성한다. 현재 등록된 GT 9장으로는 이 조건을 충족하지 않는다. 최종 Train/Test split은 평가 데이터 담당과 PM 승인 필요.

```bash
python -m ai_model.track1.prepare_sft \
  --items <APPROVED_ITEMS_JSONL> --references <APPROVED_REFERENCES_JSONL> \
  --split <APPROVED_SPLIT_JSON> --images-root /data/aihub_71784/images \
  --prompt prompt_v11_a --out <PRIVATE_TRAIN_MANIFEST_JSON>

python -m ai_model.track1.train_qlora \
  --manifest <PRIVATE_TRAIN_MANIFEST_JSON> \
  --images-root /data/aihub_71784/images --check-only

# 실제 원본 checkpoint SHA 대조 후 CUDA 사용. 별도 출력 경로 필요.
python -m ai_model.track1.train_qlora \
  --manifest <PRIVATE_TRAIN_MANIFEST_JSON> \
  --images-root /data/aihub_71784/images --model-dir <FIXED_GEMMA_SNAPSHOT> \
  --out <NEW_PRIVATE_TRAIN_RUN_DIR> --rank 8 --lr 0.0001 --epochs 1 --grad-accum 4 --seed 42
```

`<...>` 플레이스홀더는 실제 경로로 교체. `train_qlora.py`는 기존 고정 Gemma 4 E4B IT revision과 NF4/BF16, 280 image soft tokens를 재사용한다. full conversation token이 prompt token으로 정확히 시작하지 않으면 실행을 중단한다. prompt/image 토큰은 `-100`, assistant suffix만 loss에 포함한다. 샘플 전체 입력 검증 이후 학습하고, adapter를 새 Base에 재로딩한 Train 1건 forward의 loss가 유한한지 확인한다. 완료 시 `training_record.json`에 모델·설정·환경·loss·adapter 해시 저장. Test 데이터는 학습 manifest에 포함하지 않는다. Gemma의 실제 템플릿/모듈 경로 및 A10G 메모리 용량은 이 환경에서 검증하지 못했으므로 GPU 첫 실행은 1건 승인 Train smoke 확인 후 진행. 현재 API worker는 adapter 미지원이므로 실행 성공 후 혜승님과 로딩 경로·버전 계약 연결 필요.

## 4. 재현 검증 (CPU)

```bash
python -m unittest -v backend.tests.test_1203_independent_training
```

합성 fixture에서 촬영 세그먼트 제외·결정적인 split·할당 부족 차단, 승인된 Train만 변환, 부분 정답/촬영 그룹 누수/잘못된 split 거절, image hash 및 prompt hash 검사, assistant 손실 마스킹·prefix 오류 차단 확인. 실제 원천 12장 label의 촬영 그룹이 현재 카탈로그와 일치하는 것을 추가 확인. 신규 데이터 전체 스캔, CUDA 학습, adapter 재로드, 공식 평가 결과의 실행 완료를 주장하지 않는다.
