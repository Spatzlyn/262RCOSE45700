# 12/10 Track 2 검토 결과 · 8개 영상, 20개 판단 시점

윤유경 검토 JSON을 적용했다. 10개 중 8개 사용, 2개 보류. 기존 160630의 6건과 신규 7개 영상 14건을 합산했다. 기존 28개와 중복 집계하지 않는다. 190319의 접촉을 f076으로 확인하면서 f074가 추가됐다. 200531은 접촉 불분명, 190430은 직전 대상 박스 부재로 보류다. 전달본에서 190430의 접촉 값은 null이다. 예전 기록을 덮어쓰지 않는다.

| 영상 | 검토 접촉(1부터 시작) | 사용 시점 수 |
|---|---:|---:|
|160630|62|6|
|170913|32|2|
|170111|78|2|
|160908|63|1|
|200709|100|2|
|190407|113|1|
|190319|76|3|
|191214|74|3|

사람이 검토한 정답 20건을 분리된 백엔드 저장소에 등록했다. 전달된 무음본에서 v2 입력 검사 20/20 통과. AWS 원본 재검사, GPU 추론, 서버 반영과 실제 화면 검증은 별도다. 생활도로와 단지·일반도로 사례가 섞여 있고 같은 사건의 연속 관측이 포함된다.

## 기준선과 해석

| 선택 규칙 | 전체 20건 | 후보 여러 명 14건(5개 영상) |
|---|---:|---:|
|균등 무작위 기대값|52.58%|32.26%|
|박스 면적 최대|19/20|13/14|
|박스 하단 y 최대|20/20|14/14|

가장 아래에 있는 박스는 매번 유일했다. 현재 표본에서는 한 장의 위치 정보만으로도 정답 선택이 가능하다. 모델이 모두 맞혀도 시간 흐름을 이해했다고 단정하기 어렵다. 이는 표본 특성이며 정답 누출의 증거는 아니다. 위치를 직접 생성하는 과제는 별도 IoU와 Acc@0.5로 평가한다. 후보 1명인 6건을 따로 표시한다. 실패도 분모에 포함한다.

충돌까지 (0,0.5], (0.5,1], (1,1.5], (1.5,2]초 순으로 7·4·5·4건이다. 시간별 비교는 사례 진단으로 한정한다. 후속 평가에서는 화면 아래에 있는 사람이 충돌 대상과 다른 사례를 별도 모집하고 기존 결과는 보존한다.

## 실행 순서

팀 내부 Track2_Reviewed_20.zip을 AWS의 /data/aihub_71784/final_1210/track2_expansion/ 아래에 두고 최신 통합 코드 루트에서 진행한다. 이미 검토가 등록된 독립 저장소이므로 기존 28건 저장소에 덮어쓰지 않는다. 모델 담당에게는 input_all.json만 제공한다. 검토 자료와 정답은 모델에 넣지 않는다.

1. 패키지를 reviewed20 폴더로 풀고 SHA256SUMS 검사. 아래 명령은 같은 셸에서 실행한다. PY는 실제 GPU 가상환경으로 조정한다.
2. 입력 검사 후 input_summary.json이 모두 input_verified인지 확인한다. 모델은 기존 Gemma 4 체크포인트를 사용한다. 새 실행으로 20건 모두 동일 조건을 맞춘다.
3. 혜승님은 백엔드 의존성이 있는 환경에서 아래 등록 단계부터 수행한다. 원본 Run 폴더는 그대로 보존한다. 검증 실패 시 기존 디렉터리를 지우지 말고 새 경로를 사용한다.

```bash
F=/data/aihub_71784/final_1210/track2_expansion/reviewed20
V=/data/aihub_597/2.Validation
export BACKEND_STORE="$F/store"
PY="$HOME/infer/.venv/bin/python"
(cd "$F" && sha256sum -c SHA256SUMS)
python3 -m backend.tools.report_track2_reviewed
"$PY" ai_model/track2/run_track2_v2.py --candidates-json "$F/input_all.json" --video-root "$V" --out "$F/check" --check-only
python3 -c 'import json,sys; a=json.load(open(sys.argv[1])); assert len(a)==20 and all(x["status"]=="input_verified" for x in a)' "$F/check/input_summary.json"
# 위 검사 통과 후 MODEL_DIR에 실제 모델 경로를 설정하고 실행
"$PY" ai_model/track2/run_track2_v2.py --candidates-json "$F/input_all.json" --video-root "$V" --out "$F/run" --model-dir "${MODEL_DIR:?set MODEL_DIR}"
# 백엔드 등록. 다른 셸이면 F, BACKEND_STORE 재설정
python3 -m backend.tools.track2_data import-run expansion20 "$F/run" --label expansion20 --model-json "$F/run/run_meta.json"
python3 -m backend.tools.report_track2_reviewed --run expansion20 > "$F/metrics20.json"
```

연오님은 해당 저장소를 참조하는 staging에서 20건, 복수 후보 14건, 개별 영상과 판단 시점을 대조한다. 미디어는 패키지에 없으므로 AWS 원본 연결·재생·탐색을 확인한다. 보고 시 전체와 복수 후보의 선택 정확도, 직접 위치 mIoU, Acc@0.5, 형식 실패 수를 함께 제시한다.
