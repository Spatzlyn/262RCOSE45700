# Track 1 신규 12장 · Polygon v4 인계

이 버전이 이전 Box 초안을 대체한다. 기존 R1~R3 상태 36개는 유지한다. 위치와 개별 근거는 검토 중이다. 99장 및 신규 120장과 분리한다.

## 혜승님 · AWS에서 다시 생성

아래 명령은 별도 경로에 Draft만 생성한다. 기존 저장소, 운영 API, 모델 출력에는 쓰지 않는다. 원천 ZIP과 검토 결과는 팀 내부에 보관한다.

```bash
(
set -euo pipefail
umask 077
F=/data/aihub_71784/final_1210
cd /home/ubuntu/team1-model-1210
git fetch origin release/final-20261210
REV=$(git rev-parse FETCH_HEAD)
W=$(mktemp -d "$F/polygon12.XXXXXX")
git archive "$REV" backend benchmark_expand docs/final/2026-12-10/box12 | tar -x -C "$W"
cd "$W"
printf '%s\n' "$REV" > source_commit.txt
D=docs/final/2026-12-10/box12
P=/home/ubuntu/infer/.venv/bin/python
DEPS=
if test -f "$F/extra_packages_path.txt"; then DEPS=$(cat "$F/extra_packages_path.txt"); fi
export PYTHONPATH="$W:$DEPS${PYTHONPATH:+:$PYTHONPATH}"
"$P" "$D/polygon12.py" "$F" "$W/output"
cp "$D/POLYGON.md" "$W/output/"
echo "$W/output"
)
```

입력은 F 아래 consensus_proposal.jsonl, diagnostic_input.json, Polygon12.zip, test_review_blank.html. Python 환경은 기존 채점기 의존성과 Pillow 필요. 기존 진단 결과까지 비교하려면 위 생성 줄 끝에 `--model-root "$F/model"` 추가. 두 kakao_diag 폴더의 predictions가 필요하다. GPU 사용 없음.

## 파일 사용 순서

1. boxes.csv에서 사진 번호와 O/C/L 번호를 실제 ID로 변환한다. 표시 번호는 사진마다 다시 시작한다.
2. 화면은 geometry.jsonl의 item_id와 id로 연결하고 parts 안의 각 경로를 따로 닫아 그린다. 좌상단 원점, 0~1 좌표에 화면 내 실제 이미지 폭·높이를 곱하고 여백만큼 이동한다. 흰 진행 영역은 references_draft.jsonl의 driving_area다.
3. 점유 후보 53개 중 48개는 원천 윤곽이다. 반복 꼭짓점 및 교차점을 분리하고 면적 없는 선을 제거했다. 03 O2·O3의 콘, 08 O2 중앙 차량, 11 O2·O3 원거리 두 사람은 사진 기반 추정이다. 연결부 16개와 가림 경계 12개도 검토용 영역이다.
4. 01 L1은 O3 왼쪽 모서리, 03 C1은 보이는 주차 진입면으로 조정했다. 02 S441372는 PM 비점유 판정으로 제외했다. source_audit.csv에 보존했다. inspect_only.jsonl의 녹색 24개는 Box 하단과 진행 영역이 겹친 추가 확인 후보다. 실제 발·바퀴 접지는 사진으로 판단한다. 별도 합의 없이 점유 목록에 추가하지 않는다.
5. 02 O8(F_441370)은 네 조각이다. 단일 경로 필드에는 가장 큰 조각만 있고 Box는 전체 범위다. 편집기 단일 경로 재저장으로 나머지가 유실되지 않도록 geometry.jsonl을 함께 유지한다. 전체 조각 지원 또는 별도 제외 기준 합의 전 Polygon 채점 보류.
6. consensus_candidate.jsonl은 편집용, references_draft.jsonl은 백엔드 검사용이다. 현재 위치 진단은 윤곽 외접 Box와 기존 예측의 같은 종류 간 IoU 0.5 매칭이다. Polygon IoU로 보고하지 않는다. diagnostic 파일은 기존 최초 응답의 비공식 분석에만 사용한다.
7. 담당자 간 검토 원본과 합의 사유를 보존하고 포함·제외, 종류, 경계, 여러 조각 처리를 확인한 뒤 승인한다. 동일 초안을 두 검토자의 독립본으로 복제하지 않는다. 그 전에는 공식 점수, 모델 입력, 공개 Git에 넣지 않는다.
