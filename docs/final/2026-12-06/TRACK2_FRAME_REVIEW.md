# Track 2 · 원본 10건 정밀 검토와 실행 순서

> [12/10 Track 2 검토 확정 및 실행 순서](TRACK2_CONFIRMED_1210.md) · 8개 영상 20시점. 아래 이전 후보 수보다 우선한다.

43개 대표 장면 선별 후 원본 10개(각 15 fps, 150프레임)를 디코딩하고 원천 라벨 148개를 대조했다. 아래는 접촉 후보 구간을 움직여도 시간 조건에 남는 원천 대상 표시 시점이다. 범위는 화면 관찰에 따른 검토 제안이며 확정 시점이나 통계적 신뢰구간이 아니다. 영상 가장자리에서 사람이 사라지거나 넘어지는 순간만으로 접촉을 확정하지 않는다.

|영상|먼저 볼 접촉 프레임|임시 시점|처리|
|---|---|---|---|
|160630|기존 검토 62|36·39·41·43, 46, 57|기존 6건|
|170913|29~35|7·12|골목 후보, 하단 가림 확인|
|170111|74~79|70·73|상가 접근로, 노란 차량 옆 대상|
|191214|71~76|56, 64·66|접근로 비교, 42는 시간 경계|
|160908|62~65|61|단지 비교, 뒤 사람과 구분|
|200709|97~104|92·95|단지 비교, 후보 1명|
|190407|109~115|86|일반도로 비교, 후보 1명|
|190319|74~79|69·71|주거지 비교, 후보 1명|
|200531|미확정|없음|좌측 대상이 겹치고 라벨 공백이 길어 보류|
|190430|기존 검토 122|없음|직전 구간의 원천 보행자 박스 없음. f106의 빈 라벨만으로 부재 판정 금지|

기존 6건과 신규 13건을 합친 19건 모두 v2 입력 검사 통과. 전달받은 무음 영상에서 프레임 인덱스, 해상도, 후보 ID와 좌표를 검사했다. GPU 예측 및 공식 채점은 미실행이다. 검토자가 확정한 프레임에 따라 건수가 달라진다. 원본 라벨 누락, 대상 불명확, 접촉 미확정은 보류한다. 모델 결과를 보기 전에 분모를 고정한다.

선택 정확도는 전체와 복수 후보를 분리한다. 임시 19건 중 14건은 후보가 여러 명이고 5건은 1명뿐이다. 단일 후보도 직접 위치 오차는 측정할 수 있다. 생활도로와 단지·일반도로 비교군을 구분하고 각 그룹의 사고 수, 시점 수, 선택 정확도, 직접 Box IoU와 같은 분모의 단순 기준선을 함께 제시한다. 기존 28건에 19건을 더하지 않는다.

## PM 및 데이터

비공개 Track2_Review.html을 내려받아 브라우저에서 연다. 각 영상에서 최초 접촉이 보이면 그 프레임을 지정한다. 시점별 번호를 확인하고 대상이 보이지 않거나 박스가 부정확하면 제외한다. 불명확하면 보류한다. 실제 검토자 이름과 함께 전체 JSON을 한 번 저장한다. 미검토와 보류는 자동 제외된다. 별도 근거 없이 AI 제안 구간의 중앙값을 정답으로 쓰지 않는다.

## 모델 및 백엔드

최신 release/final-20261210 코드 루트, 기존 가상환경에서 실행한다. ZIP과 검토 결과는 AWS 작업 폴더에만 둔다. 신규 경로는 이미 존재하면 중단하므로 수정할 때 버전을 올린다.

```bash
P=/data/aihub_71784/final_1210/track2_expansion
V=/data/aihub_597/2.Validation
B=docs/final/2026-12-06/build_track2_expansion.py
python3 "$B" "$P/track2_private_review.zip" "$P/screen_v1"
python3 ai_model/track2/run_track2_v2.py --candidates-json "$P/screen_v1/input_all.json" --video-root "$V" --out "$P/check_v1" --check-only
```

위 단계까지는 검토 전에도 가능하다. 아래는 검토 JSON 수신 후 실행한다. 별도 저장소에만 적용하며 원래 서비스 저장소는 그대로 둔다.

```bash
F="$P/confirmed_v1"
python3 "$B" "$P/track2_private_review.zip" "$F" --decisions "$P/track2_decisions.json"
export BACKEND_STORE="$F/store"
python3 -m backend.tools.track2_data review "$F/review.jsonl" --dry-run
```

ok=true와 건수, 실제 검토 이력 확인 후 같은 셸에서 등록한다. 경흠님에게 input_all.json만 전달한다. private_audit.jsonl, 검토 ZIP, 정답과 접촉 정보는 모델 입력에 포함하지 않는다. 기존 6건을 재사용하려면 입력·실행 조건과 최초 응답 이력을 대조한다. 단일 Run으로 비교할 때는 확정 목록 전체를 같은 조건에서 실행한다.

```bash
python3 -m backend.tools.track2_data review "$F/review.jsonl"
python3 ai_model/track2/run_track2_v2.py --candidates-json "$F/input_all.json" --video-root "$V" --out "$F/check" --check-only
# 전건 input_verified 확인 후 기존 Gemma 4 로컬 경로를 MODEL_DIR로 설정
python3 ai_model/track2/run_track2_v2.py --candidates-json "$F/input_all.json" --video-root "$V" --out "$F/run" --model-dir "${MODEL_DIR:?set MODEL_DIR}"
python3 -m backend.tools.track2_data import-run expansion_v1 "$F/run" --label expansion_v1 --model-json "$F/run/run_meta.json"
```

프론트는 별도 저장소를 보는 staging에서 확인한다. 새 항목의 사진·영상은 자동 배포되지 않는다. 화면 연결 전에 실제 미디어 경로와 재생을 확인한다. 기존 저장소를 이 폴더로 덮어쓰지 않는다.
