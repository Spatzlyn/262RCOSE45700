# PM 최종 통합·검산·제출 체크리스트

> [12/09 통합 결과와 남은 인계 순서](STATUS_1209.md)를 먼저 확인하세요. 신규 12장 1차 검토, 두 모델 개발 실험, 영상 재추론 및 비교 화면 통합까지 진행했습니다. 아래 일정과 실험 대기 표시는 이전 기록입니다.

## 12/07 완료

- [x] 팀 역할별 절차와 공통 평가 명세 확정. [INSTANCE_CONTRACT.md](INSTANCE_CONTRACT.md)
- [x] 12/4 피드백별 구현과 제한 정리. [pm_result.md](pm_result.md)
- [x] 기존 저장 GT/Run/split 확인: 새 Test 0장, 개별 GT 0장, Track2 Draft 28건, 기존 Run 보존.
- [x] 신규 API 결과 산술 검산 도구 구현. [pm_final_audit.py](../../../backend/tools/pm_final_audit.py), 10 targeted CPU tests 통과.
- [ ] 실제 신규 Test 두 독립 인적 검수 및 합의. 사진 없음/정답 미확정 상태에서 대신 승인하지 않는다.
- [ ] 실제 Track 2 원천 영상 검수.
- [ ] 실제 두 모델/Track 2 실험 결과, 운영 및 미디어, 팀 브랜치 통합.

## 실제 자료 도착 직후

원본 답안은 팀 내부 경로, 서로의 답안을 먼저 볼 수 없게 유지한다. PM 검수는 TAEMUN 원본을 보기 전에 빈 HTML에서 수행하며 AI 보조본은 사람의 별도 검수로 간주하지 않는다. 후보 및 합의 도형은 모델 추론 전 고정한다.

| 인계 | 필요한 자료 | 확인 |
|---|---|---|
| 태문 | private 후보 목록, 신규 빈 HTML, 두 독립 검수본, 합의 GT, split 및 Track2 검수 | 원천 hash와 새 parent recording, P/A 근거 전수, U 이유, 대상/충돌 시점 정확한 판정 |
| 경흠 | model A/B Run 디렉터리, 실제 revision, 최초 응답 전부, Test 동일 manifest, Track2 v2 결과 | 서로 다른 checkpoint, 동일 조건, 실패 보존 |
| 혜승 | `track1_comparison.json`, `track2_report.json`, 실제 Run ID, API 접속 경로 | 공식 계약·분모·해시·오류/제외 및 저장 상태 |
| 연오 | 실제 화면 캡처 4~6장, 시연 영상, media seek 확인 | 실제 결과 숫자, 오버레이, N/A, Track2 영상/시점 |

검수 및 freeze는 [PM.md](PM.md)의 명령어를 그대로 사용. 팀원이 파일을 전달하면 아래 명령을 실행해 API 집계를 자동으로 검산한다.

```bash
cd ~/team1-pm-1210
export FINAL=/data/aihub_71784/final_1210
python3 -m backend.tools.pm_final_audit \
  --comparison "$FINAL/results/track1_comparison.json" \
  --track2-report "$FINAL/results/track2_report.json" \
  --out "$FINAL/results/pm_audit_1210.json"
python3 -m json.tool "$FINAL/results/pm_audit_1210.json"
```

기존 audit 결과의 이름과 원본은 보존. 재검산 시 새로운 출력 경로 지정. `verified`는 입력 JSON에 대한 판정·집계·버전 산술 일치이지 실제 사진/영상 검수나 배포 최종 승인 자체는 아니다. `not_ready`는 전달되지 않았거나 gate 미충족을 뜻하며 0점이 아니다. `mismatch`이면 해당 Run/필드 오류를 혜승님에게 전달하고 원본 수치를 손으로 수정하지 않는다.

### 결과 갱신 표

- PM 보고서: `pm_result.md`의 신규 동일 Test 표, Track 2 공식 결과를 갱신. 6장 Dev/28건 Draft 옛 결과는 비교용으로 유지.
- 발표 및 포스터: 동일 값, 같은 분모, 동일 cutoff 날짜를 사용한다. Type/near/size별 표본이 너무 적으면 지원 개수와 함께 탐색적 결과로 보고. 비교 조건 불일치 시 우열 표현 금지.
- 시연: 실제 두 Run 비교 → 관계별 누락 → 개별 사진 → Track2 실제 영상/시점. 화면 점수와 JSON을 대조한다.

## Git 통합

현재 팀원 전용 최종 work branches는 12/07 조회 시 아직 원격에 없음. 먼저 실제 push 확인. PM 업데이트는 공동 release에 fast-forward로 유지한다. 팀원 변경은 검토 후 전용 통합용 작업 디렉터리에서만 병합.

```bash
git fetch origin
git branch -r
git log -1 --format='%h %s' origin/release/final-20261210
git diff --stat origin/release/final-20261210...origin/work/data-final-1210
git diff --stat origin/release/final-20261210...origin/work/model-final-1210
git diff --stat origin/release/final-20261210...origin/work/backend-final-1210
git diff --stat origin/release/final-20261210...origin/work/frontend-final-1210
```

실제 존재하는 브랜치만 diff 및 merge. 비공개 이미지·영상·정답·토큰·키·모델 가중치 들어 있으면 병합 보류, 담당자에게 제거 요청. `git merge --no-ff` 단계별 진행, 충돌은 당사자 확인. `git status` 및 아래 회귀 검증. 운영 배포는 혜승 staging 통과 후에만 승인.

```bash
python3 -m unittest -v backend.tests.test_pm_final_audit backend.tests.test_final_instances backend.tests.test_1203_independent_training
python3 -m pytest -q backend/tests ai_model/track2/test_run_track2_v2.py ai_model/inference/tests/test_package.py
git status --short
```

실험 결과 검산, 실제 API/미디어 재생 및 화면 검증, 제출 원고·파일 검수, 변경 commit을 확인한 후 공동 release에 push. 미완료 항목은 기존 문서에서 삭제하거나 성공으로 변경하지 않고 제출 상태로 명시. 근거 자료와 코드·보고서의 날짜 일치 확인.

## 마지막 PM 승인 항목

- [ ] 독립 Test 전수 검수 및 해시·scope freeze
- [ ] 두 실제 checkpoint 및 비교 계약 일치, PM arithmetic audit verified
- [ ] Track2 평가 eligible 분모 및 제외 사유, 대상·직접 위치와 기준선
- [ ] 화면–API 숫자, 영상 재생/seek, 최종 시연 및 로컬 백업
- [ ] 전체 코드 통합 및 과거 Run 보존, 원천/비밀 미포함
- [ ] 제출용 PDF·발표·포스터 수치 및 출처 일치, 제출 완료 시각 기록
