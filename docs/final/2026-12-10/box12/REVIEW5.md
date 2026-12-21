# Track 1 신규 12장 · PM 검토 반영 v5

기존 사진 단위 R1~R3 상태 36개 유지. 03·04·10·11 외에 PM 추가 수정 요청 없음. 개별 근거는 Draft 유지. PM 검토만으로 두 검토자의 독립 합의를 기록하지 않는다.

## 변경점

- 03 C1은 같은 주차 진입 경계 중 흰 차 쪽과 트럭 쪽 두 구간을 표시한다. 가려진 구간 제외. 연결부 한 개로 집계한다.
- 04 왼쪽 주차 구획과 도로 사이에 실제 출입 가능한 면이 있어 C3 추가. 모든 주차면을 자동으로 연결부로 분류하지 않는다. SUV는 H1으로 표시한다.
- 10 오른쪽 보행자 2명은 화면 밖에 발이 있다. 보이는 윤곽까지만 H1·H2로 표시한다.
- 11 앞사람 H1의 발은 황색선에 걸쳐 있다. 뒷사람 H2의 접지는 불명확하다. 황색선 접촉과 진행 영역 안쪽 침범을 구분한다.
- H 5개는 주의 대상이다. 현재 점유 미확정이며 음성 정답으로 사용하지 않는다. 사진 10만으로 미래 충돌 여부나 이동 방향은 알 수 없다.

## 연오님 · 표시

geometry.jsonl의 82개 근거와 attention.jsonl의 주의 대상 5개를 item_id로 연결한다. H는 기본 화면에 주황색으로 표시한다. 각 레코드의 parts를 조각별로 닫아서 그린다. 좌표는 좌상단 원점, 이미지 폭과 높이 기준 0~1이다. 02 O8은 네 조각, 03 C1은 두 조각이다. H의 note를 함께 표시한다. inspect_only.jsonl 20개는 검토 이력이며 기본 화면에서 숨긴다.

## 혜승님 · 채점

references_draft.jsonl은 기존 백엔드 호환용이다. 점유 53개, 연결부 17개, 가림 12개다. 단일 경로 필드에는 가장 큰 조각만 있다. 전체 윤곽은 geometry.jsonl로 보존한다. boxes.csv의 외접 상자는 전체 조각을 포함한다. 특히 03 C1은 중간에 가려진 차체도 상자에 포함되므로 Box 일치만으로 윤곽 일치를 주장할 수 없다. 기존 진단은 Box IoU 기준이며 공식 성적에 포함하지 않는다.

attention.jsonl은 별도 표시용이다. 기존 채점기는 이 파일을 자동 해석하지 않는다. 향후 공식 채점 시 H와 일치하는 예측이 오탐으로 처리되지 않도록 모호 대상 제외 규칙을 적용하거나 해당 사진의 해당 위치 지표를 보류한다. 모델 입력에 정답 및 H를 넣지 않는다. 별도 우선순위 성능을 보고하려면 예측 형식, 정답 검수와 지표가 더 필요하다.

## AWS 재생성

기존 POLYGON.md의 명령 블록에서 생성 스크립트 이름 polygon12.py를 review5.py로 바꾸고 복사 문서 이름도 REVIEW5.md로 바꾼다. 또는 아래를 그대로 실행한다. GPU와 기존 운영 저장소 변경은 필요 없다.

```bash
(
set -euo pipefail
umask 077
F=/data/aihub_71784/final_1210
cd /home/ubuntu/team1-model-1210
git fetch origin release/final-20261210
REV=$(git rev-parse FETCH_HEAD)
W=$(mktemp -d "$F/polygon_v5.XXXXXX")
git archive "$REV" backend benchmark_expand docs/final/2026-12-10/box12 | tar -x -C "$W"
cd "$W"
D=docs/final/2026-12-10/box12
DEPS=
if test -f "$F/extra_packages_path.txt"; then DEPS=$(cat "$F/extra_packages_path.txt"); fi
export PYTHONPATH="$W:$DEPS${PYTHONPATH:+:$PYTHONPATH}"
/home/ubuntu/infer/.venv/bin/python "$D/review5.py" "$F" "$W/output"
cp "$D/REVIEW5.md" "$W/output/"
echo "$REV" > "$W/output/source_commit.txt"
echo "$W/output"
)
```

중간 v4 집계 후 마지막 v5 줄을 확인한다. 선택적으로 생성 명령에 --model-root "$F/model"을 붙이면 기존 최초 응답 진단도 재생성한다. 개인 검토 파일과 원천 자료는 비공개로 관리한다.
