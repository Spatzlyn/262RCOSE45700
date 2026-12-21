# 12월 10일 합의 완료

[확정 GT 다운로드 및 AWS 등록 안내](AGREED.md)를 먼저 확인하세요. 아래는 합의 전 기록입니다.

# Track 1 · PM 검토 반영 v5

[최신 생성 명령 및 표시·채점 안내](REVIEW5.md)를 사용하세요. 03 연결 경계 보완, 04 주차 진입부 추가, 04·10·11 주의 대상 5개 분리. 아래는 이전 버전입니다.

---

# Track 1 · 12장 Polygon 검토

[이전 v4 생성 및 연동 방법](POLYGON.md)부터 확인해 주세요. 01~03 수정과 원천 윤곽을 반영했습니다. 아래 v2 명령은 이전 결과 재현용입니다.

---

# Track 1 · 12장 개별 Box 인계

12월 10일 공동 검토 후보 v2. 기존 PM 승인 상태 36개는 유지한다. 이번 파일은 사람의 개별 근거 전수 합의 전 Draft다. 신규 120장과 기존 99장에는 적용하지 않는다. 원본과 정답은 팀 AWS에 두고 이 폴더의 코드로 같은 파일을 생성한다.

## 혜승님 실행 순서

팀 AWS에서 아래 전체 블록 실행. 기존 작업 브랜치와 서버 저장소는 변경하지 않는다. GPU 불필요. 마지막에 출력되는 새 폴더를 사용한다.

```bash
(
set -euo pipefail
umask 077
F=/data/aihub_71784/final_1210
cd /home/ubuntu/team1-model-1210
git fetch origin release/final-20261210
W=$(mktemp -d "$F/box12.XXXXXX")
git archive FETCH_HEAD backend docs/final/2026-12-10/box12 | tar -x -C "$W"
cd "$W"
git_sha=$(git -C /home/ubuntu/team1-model-1210 rev-parse FETCH_HEAD)
echo "$git_sha" > source_commit.txt
export PYTHONPATH="$W:$(cat "$F/extra_packages_path.txt")${PYTHONPATH:+:$PYTHONPATH}"
P=/home/ubuntu/infer/.venv/bin/python
S=docs/final/2026-12-10/box12
"$P" "$S/make_instances.py" "$F/consensus_proposal.jsonl" "$W/output"
"$P" "$S/source_audit.py" "$F/test_review_blank.html" "$W/output"
echo "$W/output"
)
```

추가 진단은 위 make_instances.py 실행 줄에 `--model-root "$F/model"`을 붙여 새 폴더에서 실행한다. kakao_diag_a와 kakao_diag_b의 기존 predictions가 있을 때만 사용한다. 공식 저장소 import와 freeze는 실행하지 않는다.

## 파일 구분

- references_draft.jsonl은 백엔드용 12행이다. 각 행이 reference다. Draft이므로 공식 instance 점수는 제외되어야 한다. 공개 API나 모델 입력으로 노출하지 않는다.
- consensus_candidate.jsonl은 편집기와 합의 도구용이다. 각 행에 editor와 reference가 함께 있다. boxes.csv는 정규화 xyxy 81개와 ID, 종류, 변경 여부를 제공한다.
- audit.jsonl에 원래 후보, 제외 제안, 수정 ID, 확인 사항을 보존한다. inspect_only_960x540은 검토 화면 좌표이며 채점 대상이 아니다.
- source_audit.csv는 원천 106개 대조표다. R1에 연결된 원천 ID 48개, 노면 시설 7개, 미연결 중 Box 하단 25%가 D와 겹치는 25개, 겹치지 않는 26개다. 중첩은 확인 순서를 정하는 보조 정보다. 실제 발·바퀴 접지와 주차면을 대조해야 한다.
- decisions_blank.jsonl은 전부 미승인이다. 두 독립 검수 원본이 있는 경우에만 실제 합의 사유와 전수 확인 여부를 기록해 [기존 승인 절차](../../2026-12-06/PM.md)를 따른다. 합의안을 복제해 독립본으로 사용하지 않는다. 독립본이 없으면 공동 검토로 표시하고 공식 동결을 보류한다.

## 무엇이 달라졌나

| 장면 | 수정 또는 확인할 내용 |
|---|---|
| 01 | 오른쪽 화물차 뒤 통로와 원거리 이륜차 종류 |
| 02 | 반대편 차로 범위와 끝 교차부 차량. R2 U는 개별 채점 제외 |
| 03 | 오른쪽 콘과 왼쪽 주차면 접지 |
| 04 | 구획 안 SUV 제외 제안, 전방 T자 연결 경계 추가 제안 |
| 05 | 빈 노면에서 오른쪽 차단 경계로 이동. R2 A와 R3 P 근거 재확인 |
| 06 | 좌우 가림 경계를 차체 쪽으로 이동. 원천 이륜차 분류 확인 |
| 07 | 가까운 왼쪽 차량의 바퀴와 오른쪽 진입 가능성 |
| 08 | 중앙 흰 차 추가, D 바깥 주황 표지 제외 제안 |
| 09 | 가림 표시를 좌측 흰 차 뒷부분으로 이동 |
| 10 | 우측 전경 두 사람의 발과 화물차 옆 인물 구분 |
| 11 | 원거리 오른쪽 두 사람 분리, 왼쪽 불명 대상 보류 |
| 12 | 좌우 차단 경계 조정, 전방 T자 연결 경계 추가 제안 |

04와 12의 전방 연결부는 동일한 범위 기준으로 결정한다. 기존 상태와 모순이 생기면 사유를 남겨 새 버전으로 검토한다. 새 사각형은 Box 표시용이다. 실제 윤곽이나 접지 y의 검수를 주장하지 않는다. 검수자 클릭이 없는 접지값은 null이다.

## 로컬 연동 검사

기존 진단 12장에 대해 check_reference 및 단순 도형 검사 통과. 기존 두 모델 최초 응답 24개 모두 공식 score_item에서 개별 점수 제외 확인. 별도의 진단 경로에서만 형식 검사와 동일 종류 IoU 0.5 일대일 매칭을 적용했다. A는 5장만 형식 통과, B는 0장이다. A에서 R1 후보 53개 중 38개가 형식 실패 장면에 속하며 남은 15개 중 2개가 대응됐다. R2와 R3의 대응은 없었다. 후보 변경 시 달라지는 진단이며 최종 점수나 순위로 사용하지 않는다. 기존 예측을 확인한 후의 재검토이므로 독립 블라인드 Test로 보고하지 않는다.
