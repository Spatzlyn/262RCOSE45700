# 12/10 최종 실험 순서

12/04 멘토 요청의 핵심은 동일 장면에서 두 모델을 비교하고 어떤 대상을 놓쳤는지 개발자가 확인하는 것이다. 아래 순서가 이전 일정표보다 우선한다. 새 학습은 비교 이후로 둔다. 영상 시간 확장은 팀의 추가 검증안이다.

## 1. 지금 설명할 수 있는 결과

- 개발 3장 selfcheck01 최초 형식 통과는 Gemma 4 E4B IT 2/3, Gemma 3 4B IT 0/3. 인식 정확도는 이 값으로 판단할 수 없다.
- PM 승인 12장 상태는 전부 P라고 답해도 R1 12/12, R2 9/12, R3 8/12, 전체 29/36(80.6%). 상태 점수끼리만 비교한다. R1 부재 오탐률은 측정 불가. 향후 빈 진행 영역 사례를 별도 확보한다.
- 검토안 R1 근거 54개는 보행자 10, 차량·이동수단 40, 기타 4개다. Box 면적이 화면 1% 미만인 대상 32개, 1% 이상 5% 미만 12개, 나머지 10개. 접지점 미기록 시 거리 효과는 미산출. 전수 검수 전에는 객체별 잠정 일치로만 해석한다.
- [공식 절차](INSTANCE_CONTRACT.md)는 같은 유형과 Box IoU 0.5 이상을 일대일 대응하고 누락에 민감한 F2를 사용한다. 미일치가 실제 미검출인지, 잘못된 분류·위치·근거 연결인지 사진에서 확인한다. 정답 Polygon이 없는 경우 Box 결과로 명시한다.

## 2. AWS 공통 준비

기존 작업을 보존하는 별도 체크아웃을 쓴다. 아래 변수는 각 터미널에서 설정한다. 경흠님은 Dev 때 사용한 두 체크포인트 경로와 revision을 먼저 대조한다. config 해시만으로 가중치 동일성을 보장할 수 없다.

```bash
cd ~/team1-model-1210
git fetch origin release/final-20261210
git worktree add --detach ~/team1-close-1210 origin/release/final-20261210
cd ~/team1-close-1210
export F=/data/aihub_71784/final_1210
export BACKEND_STORE="$F/store"
PY="$HOME/infer/.venv/bin/python"
# 실제 가상환경이 다르면 PY 변경. A_DIR과 B_DIR은 기존 Dev 모델 디렉터리
ls "$F/model"/dev_{a,b}_selfcheck01/run.json "$F/model/track1_final_prompt_choice.json"
ls "$F/test_manifest.json"
```

이미 동일 조건 실측이 있으면 아래 report에 실제 경로를 사용한다. 재실행으로 좋은 응답을 고르지 않는다. 새 실행은 기존 출력 경로가 있으면 중지한다. 기본 runner의 추가 지시문 해시 5207ad4e와 Dev 선정본 cde2e3f4가 달라 아래 전용 명령을 사용한다. 선정본 원문과 두 Dev 설정이 맞지 않으면 중단한다.

### A. 정식 동결 완료 시 우선 실행

혜승님이 [등록·동결 절차](BACKEND.md)의 독립 검토 기록, 분리 및 객체 검수 조건과 manifest를 확인한다. 경흠님은 아래 첫 두 줄 실행. 완료 후 혜승님은 동결 저장소를 지정한 환경에서 나머지를 진행한다. 단계별로 성공 여부 확인 후 다음 줄 실행.

```bash
"$PY" -m backend.tools.kakao_pair run "$F" "${A_DIR:?}" "${B_DIR:?}"
"$PY" -m backend.tools.kakao_pair run "$F" "$A_DIR" "$B_DIR" --execute
python3 -m backend.tools.kakao_pair report "$F/model/kakao_test_a" "$F/model/kakao_test_b" "$F/kakao_report"
cat "$F/kakao_report/comparison.md"
for x in a b; do python3 -m backend.tools.final_track1 import-run "$F/model/kakao_test_$x" --dry-run; done
# 양쪽 검증 후에만 등록
for x in a b; do python3 -m backend.tools.final_track1 import-run "$F/model/kakao_test_$x"; done
```

### B. 독립 기록이나 전수 검수가 마감까지 불가능할 때만 사용

PM이 범위를 결정하고 혜승님이 내부 consensus_proposal.jsonl 원본을 F 바로 아래에 둔다. 태문님은 selection/items_proposed.jsonl과 이미지 경로 확인. 기존 12장을 사용한 진단으로 표기한다. 결과 확인 후 이 자료로 튜닝하거나 재선정하면 새 독립 Test가 필요하다. A와 B를 둘 다 돌려 더 좋은 결과를 선택하지 않는다.

```bash
python3 -m backend.tools.kakao_diagnostic prepare "$F"
# 모델에는 diagnostic_input.json과 이미지로만 장면 전달
"$PY" -m backend.tools.kakao_pair run "$F" "${A_DIR:?}" "${B_DIR:?}" --diagnostic
"$PY" -m backend.tools.kakao_pair run "$F" "$A_DIR" "$B_DIR" --diagnostic --execute
python3 -m backend.tools.kakao_diagnostic report "$F"
cat "$F/diagnostic_report/comparison.md"
```

이 경로는 승인 상태 36개와 객체 검토안 일치만 집계한다. 독립 Test 등록·공식 종합점수·검수자 일치도 산출은 하지 않는다. 원본 해시 불일치 시 파일을 임의 수정하지 않는다.

## 3. 결과를 화면과 발표에 반영

혜승님은 comparison.md와 details.json을 팀 내부 공유. 연오님은 정식 Run이면 같은 장면의 두 모델과 정답을 나란히 표시하고, 진단이면 별도 표에 진단 표시. 실패 원문과 정상 출력 내 미일치를 구분한다. 유경님은 보행자와 차량의 분모, 작은 객체 비중, 개선·악화 사례를 각각 한 장씩 확인한다. 차이가 없으면 공통 실패를 제시한다. 출력 실패가 지배적이면 스키마 개선부터, 유효 응답에서도 작은 보행자 미일치가 반복되면 해상도와 근거 위치를 먼저 점검한다. 작은 표본의 모델 우열을 일반화하지 않는다.

## 4. Track 2 우선순위

먼저 [기존 20건 실행 및 채점](TRACK2_CONFIRMED_1210.md) 완료. 8개 영상 20시점 중 복수 후보는 5개 영상 14시점이다. 위치만으로 20/20이므로 현재 프레임만 볼 때와 이전 프레임도 볼 때를 비교한다.

추가 탐색은 접촉 검토가 끝난 8개 영상에서 15fps 기준 31~60프레임 전, 원천 대상 표시가 정확히 하나인 모든 라벨을 추렸다. 190407 f076, 191214 f042, 160630 f007·011·016·021·028의 7건이다. 박스 하단 규칙은 원천 표시와 3/7 일치, 복수 후보에서 2/6 일치. 4개 불일치 중 3개가 동일 사고다. 사후 선택한 구간이며 기존 20건과 합산하지 않는다. 사고 없는 장면의 경보 성능도 추정할 수 없다.

태문님은 내부 Track2_Early7.zip의 review.html에서 좌측 대상과 우측 접촉 인물이 같은지, 박스 누락·중복·가림이 있는지 7행으로 기록한다. 불명확한 항목은 보류한다. 아래 조기 비교는 원천 표시 기준 탐색 전용이며 검토 결과가 다르면 그 항목을 명시하고 새 버전으로 재계산한다. 정답과 접촉 화면은 모델 입력 금지.

```bash
T="$F/track2_expansion"
R="$T/reviewed20"
V=/data/aihub_597/2.Validation
unzip -n "$T/Track2_Early7.zip" -d "$T/early7"
E="$T/early7"
# 각 조건은 별도 출력. GPU 시간이 짧으면 조기 7건 쌍부터 수행
for m in early-single early-history; do
  "$PY" ai_model/track2/run_track2_v2.py --mode "$m" --candidates-json "$E/input.json" --video-root "$V" --model-dir "${A_DIR:?}" --out "$E/$m" || break
done
python3 -m backend.tools.kakao_video "$E/draft.jsonl" "$E/early-single" "$E/early-history" --early-draft
for m in single history; do
  "$PY" ai_model/track2/run_track2_v2.py --mode "$m" --candidates-json "$R/input_all.json" --video-root "$V" --model-dir "$A_DIR" --out "$R/$m" || break
done
python3 -m backend.tools.kakao_video "$R/store/track2/references.jsonl" "$R/single" "$R/history"
# AWS 전체 후보 추가 탐색. 접촉 이후·중복·도로 범위 밖 사례는 제외
SCRIPT="$PWD/docs/final/2026-12-06/find_challenges.py"
(cd "$T" && python3 "$SCRIPT")
```

두 조건의 마지막 화면·번호·질문을 맞추고 과거 영상 제공 여부만 바꾼다. 기존 v2와 질문이 달라 두 조건끼리만 비교한다. gained는 과거 화면 추가 후 맞힌 수, lost는 반대로 틀린 수다. 무효 응답도 분모에 넣는다. 이 비교는 선택 정확도용이다. 직접 위치 추정은 기존 20건 IoU로 따로 보고한다. 로컬 입력 검사에서 20건과 7건 모두 두 조건 통과. 실제 모델 성능은 서버 실행 후 기입한다.
