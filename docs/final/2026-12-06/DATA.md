# 한태문님 · 데이터 마무리

> [12/09 통합 결과와 남은 인계 순서](STATUS_1209.md)를 먼저 확인하세요. 신규 12장 1차 검토, 두 모델 개발 실험, 영상 재추론 및 비교 화면 통합까지 진행했습니다. 아래 일정과 실험 대기 표시는 이전 기록입니다.

목표: 신규 생활도로 독립 Test 10~12장(권장 12장), 개별 R1/R2/R3 합의 GT, Track 2 4개 영상·28개 판단 시점 검수. 12/8 화요일 18시까지 Test 인계, Track 2는 12/7 월요일 저녁 우선, 최종 파일 정리 12/10 목요일 12시. 채점/검수 도구 준비 완료; 실제 사람 검수 필요.

## 0. 시작 위치

- [공동 시작 브랜치](https://github.com/Spatzlyn/262RCOSE45700/tree/release/final-20261210)
- [개별 관계 판정 기준](https://github.com/Spatzlyn/262RCOSE45700/blob/release/final-20261210/docs/final/2026-12-06/INSTANCE_CONTRACT.md)
- [기존 라벨링 가이드](https://github.com/Spatzlyn/262RCOSE45700/blob/release/final-20261210/data_handoff/pilot6/ANNOTATION_GUIDELINE.md)

기존 팀 AWS Ubuntu SSH 접속. 아래 명령은 새 폴더에 실행. 같은 폴더가 이미 있으면 기존 작업 여부를 확인하고 그 폴더에서 이어서 진행(삭제 금지). Python 의존성 부족 시 팀 백엔드 venv 사용 또는 별도 venv에 backend/requirements.txt 설치.

```bash
git clone --single-branch --branch release/final-20261210 https://github.com/Spatzlyn/262RCOSE45700.git ~/team1-data-1210
cd ~/team1-data-1210
git switch -c work/data-final-1210
export FINAL=/data/aihub_71784/final_1210
umask 077
mkdir -p "$FINAL"
ls -ld /data/aihub_71784/images /data/aihub_71784/labels
python3 -c 'import PIL,numpy,scipy,jsonschema'
```

## 1. 신규 후보 선정 (12/7 오전)

- [ ] 아래 스크립트 실행. 원본 JSON에서 부모 recording timestamp 추출, 기존 촬영 그룹 및 hash 중복 제외, 녹화 그룹별 한 장의 후보 추출. 기존 12장은 Dev 고정. 신규 학습 후순위이므로 Train 0.

```bash
python3 -m backend.tools.prepare_independent_track1 \
  --images-root /data/aihub_71784/images \
  --labels-root /data/aihub_71784/labels \
  --train-groups 0 --dev-groups 0 --test-groups 16 \
  --seed 42 --version v12-independent-20261210 \
  --out "$FINAL/selection"
python3 -m json.tool "$FINAL/selection/report.json"
python3 -m backend.tools.build_instance_review \
  --items "$FINAL/selection/items_proposed.jsonl" \
  --assignments "$FINAL/selection/split_proposed.json" --split test \
  --images-root /data/aihub_71784/images \
  --out "$FINAL/candidate_preview.html"
```

16개 그룹 부족 시 PM에 공유하고 출력 디렉터리가 없는 것을 확인한 뒤 --test-groups 12로 실행. 기존 Dev로 채우지 않기.

- [ ] VS Code Remote SSH의 파일 탐색기/SFTP로 candidate_preview.html을 다운로드 후 브라우저에서 열기. 원본 사진 포함, GitHub/공개 채팅 업로드 금지.
- [ ] 후보 중 서로 다른 주야·날씨·도로 구조·보행자/차량, R1/R2/R3 양성 및 여러 점유·가림 사례가 포함되도록 12장 추천. 각각 양성 1건 이상, 복수 관계 사례 필수. 같은 위치나 연속 장면처럼 보이는 경우 제외.
- [ ] 유경님과 사진을 함께 보고 선정 합의. 모델 실행 전 확정.
- [ ] 합의 ID를 한 줄에 하나씩 nano에 입력. Ctrl+O, Enter, Ctrl+X 저장.

```bash
nano "$FINAL/test_ids.txt"
python3 -m backend.tools.final_track1 approve-split \
  --proposed "$FINAL/selection/split_proposed.json" \
  --test-ids "$FINAL/test_ids.txt" --out "$FINAL/split_approved.json"
python3 -m backend.tools.build_instance_review \
  --items "$FINAL/selection/items_proposed.jsonl" \
  --assignments "$FINAL/split_approved.json" --split test \
  --images-root /data/aihub_71784/images --out "$FINAL/test_review_blank.html"
```

- [ ] 유경님에게 동일 빈 test_review_blank.html 위치 전달. 혜승님에게 items_proposed.jsonl 및 split_approved.json 위치 전달.

## 2. 독립 라벨링 (12/7~12/8)

- [ ] test_review_blank.html 다운로드 후 Chrome에서 열기. 검수자에 한태문 입력. 다른 사람/모델 답안 확인 전 본인 답안 작성.
- [ ] 각 사진에서 D 모드 선택 → 도로의 실제 진행 공간 꼭짓점 순서대로 클릭 → 도형 등록 → D 판단 근거 입력.
- [ ] R1 모드 → 객체 종류 선택 → 실제 발/바퀴 접지가 D 안인 객체의 보이는 외곽 클릭 → 접지점 찍기 모드에서 실제 접지 선택(애매하면 비움) → 도형 등록. 해당하는 객체 모두 반복. 주차차량이라고 자동 점유 아님.
- [ ] R2: 실제 연결 경계마다 도형을 별도 생성. 출입구가 보인다고 무조건 연결 아님.
- [ ] 전방 가림/측방 가림: 판단에 필요한 관찰 가능한 물리적 가림 단서마다 도형 표시, 가림 발생 객체 종류 선택. 안 보이는 공간의 윤곽 발명 금지.
- [ ] 관계별 P/A/U + 이유. P인 경우 전체 개별 근거 표시, A는 근거 없음, U는 실제 불확실(미입력 아님). R3 자동 합산. 한 R3 안에서도 분리 가능한 가림을 각각 표시.
- [ ] 중간 저장 가능. 본인 파일만 다시 불러와 이어서 작성. 최종 독립 답안 저장에서 누락이 없어야 저장됨.
- [ ] 다운로드 파일을 test_review_taemun.jsonl로 이름 변경해 AWS의 "$FINAL"로 전송. 독립본은 수정하지 않음.

합의 단계(유경님이 아래 명령을 1회 실행; 태문님은 결과 파일을 함께 검토, 중복 실행하지 않기):

```bash
python3 -m backend.tools.approve_instance_reviews \
  --review-a "$FINAL/test_review_taemun.jsonl" \
  --review-b "$FINAL/test_review_yookyung.jsonl" compare \
  --out "$FINAL/review_differences.jsonl" \
  --decisions-template "$FINAL/decisions_template.jsonl"
```

- [ ] review_differences.jsonl의 장면별 상태·개수·IoU 매칭 차이 확인. 실제 사진·도형 대조 후 합의.
- [ ] 유경님이 합의 도형을 consensus.jsonl, 개별 instance/Polygon 확인 여부와 사유를 decisions.jsonl로 작성. 불확실 후보 때문에 전체 개수를 확정할 수 없으면 승인 보류, PM과 모델 실행 전 교체/제외.
- [ ] PM이 승인 도구 실행 후 references_approved.jsonl을 혜승님에게 전달. 전체 객체·대응 검수 플래그는 false; 정확히 core instance 승인 범위만 사용.

## 3. 기존 Dev 보완 (신규 Test 우선)

미검수 3장: candidate_01061246, candidate_01065774, candidate_01058027. 기존 상태 검수 9장 보존. 시간이 남으면 위 세 장과 pilot_002/pilot_003/pilot_005 대표 장면을 같은 도구(위 명령에서 --assignments 대신 --item-id 반복)로 검수. 별도 Dev 검증 파일/Store로 관리; 기존 과거 Run이 참조하는 GT를 교체하지 않기.

## 4. Track 2 영상 검수 (12/7 우선)

```bash
export VIDEO_ROOT=/data/aihub_597/2.Validation
ls -ld "$VIDEO_ROOT"
ffmpeg -version | head -n 1
python3 -m backend.tools.build_track2_review \
  --video-root "$VIDEO_ROOT" --out "$FINAL/track2_review_packet"
```

경로가 없으면 이미 전달한 사고 영상의 실제 루트를 확인해 VIDEO_ROOT 변경. manifest의 영상 상대경로와 일치해야 함.

- [ ] n_clips 4, n_decisions 28 확인. track2_review_packet 폴더 통째로 private 다운로드, review.html 열기(상대경로 프레임 필요).
- [ ] 슬라이더 및 ±1 frame 버튼으로 최초 실제 차량-보행자 물리 접촉을 찾아 ‘최초 충돌로 기록’ 클릭. 1-based label frame. 불명확하면 불확실 버튼.
- [ ] 각 판단 시점 버튼을 눌러 실제 사고 대상 보행자 후보 번호 선택. 시점마다 번호가 달라질 수 있음. 180227 영상의 겹친 Box 2개는 동일 인물인지 확인, 정확한 하나만 선택 및 사유 기록.
- [ ] 불명확하거나 대상이 안 보이면 ‘대상 미확정/보이지 않음’ + 사유. 28개 모두 기록.
- [ ] 검수자 이름 → JSONL 저장 → "$FINAL/track2_review_taemun.jsonl"로 전송.
- [ ] 유경님과 충돌 직전/충돌 프레임, 대상 및 180227 재확인. 합의본 "$FINAL/track2_review_approved.jsonl"에 실제 검수자 목록 및 수정 기록 추가. 혜승님에게 전달.
- [ ] event_time_status=Missing인 영상은 점수 제외. 임의 frame 금지.

## 5. 최종 인계

- [ ] 12/7: 추천 Test ID, Track 2 검수 상태 공유.
- [ ] 12/8 18시: 독립 검수본·승인 split·합의 GT·실제 영상 검수 전달. 모델 담당에게 GT 대신 혜승님이 발행한 입력 manifest만 전달.
- [ ] 12/10 12시: docs/final/2026-12-06/data_result.md에 실제 수량·분포·검수·제외 사유·경로 요약. 원본 이미지/영상/라벨, HTML 및 private GT는 승인된 AWS 경로에서만 보관.

```bash
git status --short
git add docs/final/2026-12-06/data_result.md
git diff --cached --stat
git commit -m "Finalize data review summary"
git push -u origin work/data-final-1210
```

완료 기준: 새 촬영 그룹/해시 독립, 독립본 2개+합의본, 검수된 관계 개별 목록, Track 2 4/28 검수 또는 명확한 제외 사유, backend 검증 통과.
