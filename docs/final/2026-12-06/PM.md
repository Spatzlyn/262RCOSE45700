# 윤유경님 · PM 마무리

> [12/09 통합 결과와 남은 인계 순서](STATUS_1209.md)를 먼저 확인하세요. 신규 12장 1차 검토, 두 모델 개발 실험, 영상 재추론 및 비교 화면 통합까지 진행했습니다. 아래 일정과 실험 대기 표시는 이전 기록입니다.

전체 마감 12/10 목요일 23:59 KST. 12/6 공동 구현·명세와 팀별 인계 준비 완료, 실제 신규 GT 및 GPU 실험은 미완료. 같은 Test의 서로 다른 모델 비교와 개별 오류 분석을 최종 성과로 잡고, QLoRA/Track3는 최우선에서 제외.

## 12/07 PM 작업 결과

- 평가 계약 및 범위 확정: [INSTANCE_CONTRACT.md](INSTANCE_CONTRACT.md), [v1.2 기술 명세 PDF](T1_SRS_v1.2_Addendum.pdf). 기존 승인 상태/Run 보존, 신규 독립 Test에 core instance 범위 적용.
- 최종 문서 및 발표의 제출 전 초안: [보고서](pm_result.md), [포스터](Team1_Final_Poster_Draft.pdf), [발표자료](https://chatgpt.com/space/page_c2712c81a6a88191bc0f1204932c0012), [대본](PRESENTATION_SCRIPT_1210.md).
- 신규 결과 검산 도구 및 통합 절차: [제출 가이드](SUBMISSION_GUIDE.md), CPU 회귀 63 passed / 1 skipped. 새 실제 GT 및 Run 수치를 입력하지 않았으므로 공식 최종 점수는 N/A.
- 아래 기존 체크리스트는 실제 사진 독립 검수, 합의/동결, 실제 GPU·API·재생/운영 확인의 인수 조건으로 유지한다.

## 0. 공동 브랜치·마감 기준

- [공동 시작 브랜치](https://github.com/Spatzlyn/262RCOSE45700/tree/release/final-20261210)
- [최종 평가 명세 추가본](https://github.com/Spatzlyn/262RCOSE45700/blob/release/final-20261210/docs/final/2026-12-06/INSTANCE_CONTRACT.md)
- [진행 안내 및 구현 파일 위치](https://github.com/Spatzlyn/262RCOSE45700/tree/release/final-20261210/docs/final/2026-12-06)

| 기한 | 확인·인계 |
|---|---|
| 12/7 오전 | 태문 신규 후보 선정 + 유경 공동 Test 선택 |
| 12/7 저녁 | 태문 Track 2 검수, 경흠 두 모델 Dev 호환, 혜승 staging API, 연오 화면 |
| 12/8 18시 | 태문·유경 Test 독립 GT 및 합의 → 혜승 freeze → 경흠 입력 manifest |
| 12/9 12~18시 | 경흠 2종 실제 추론 및 Track 2 → 혜승 실채점 → 연오 화면 연결 |
| 12/10 12시 | 실제 결과/미디어/시연 확보, 통합 확인 |
| 12/10 18시 | 오류 수정 및 기능 동결 |
| 12/10 21시 | 최종 README/명세·보고서·발표/포스터·제출 점검 |
| 12/10 23:59 | 제출 마감 |

## 1. 평가 계약 PM 확정

- [x] 공용 브랜치 및 담당자 안내에서 INSTANCE_CONTRACT.md 공유. R1 각각 점유 객체, R2 각각 연결 영역, R3 각각 가림 단서; 상태 P/A/U와 구분.
- [x] IoU 0.5 같은 종류 1:1, FN/FP, 가중 F2 및 50:50 종합 점수. near/mid/far=2/1.5/1, 근접도 불확실=1. 실제 거리가 아니라 검수 접지 y 사용. size 별도 분리. 분모 없는 N/A, Strict Pass 전부 충족.
- [x] Box IoU와 Polygon 표시 분리. 이전 교수님 요청에 맞게 검수 Polygon 표시 및 원본 윤곽 보존, 모델이 Box만 출력하는 현재에는 Polygon IoU 완료라 하지 않기.
- [x] 의도 및 변경 이력: 12/4 미팅의 여러 관계 개별 채점, 누락 가중, 근접도, geometry, 세부 통계, 모델 비교를 추가. 기존 상태/대응 기준 및 과거 Run 변경 금지.
- [x] 우선순위 결정: 기한 내 10~12 신규 Test와 2개 실제 서로 다른 VLM 결과를 우선. 평가 표본 부족 시 독립성을 희생하지 않고 범위와 한계 명시.

## 2. 데이터 결정 및 두 번째 검수자 (12/7~8)

- [ ] 태문님이 private 후보 HTML을 전달하면 사진을 보며 신규 12장을 고름. 기존 Dev 및 연속/중복 위치 제외, 세 관계 양성·복수 관계·보행자/차량 분포 확보. test_ids.txt 작성은 태문님이 담당.
- [ ] Test 목록 고정 후 빈 test_review_blank.html 파일을 받아 본인의 답안을 독립 작성. 태문님 원본 먼저 보지 않음. D, 개별 R1/R2/전·측방 R3 geometry, 유형, 실제 접지 y(없으면 빈칸), P/A/U 및 이유. HTML 작동 방법은 태문 페이지와 동일.
- [ ] 최종 독립 JSONL 저장 → test_review_yookyung.jsonl 이름으로 팀 AWS private 경로 전송. 태문님 파일과 독립본 보존.
- [ ] Track 2: 태문님과 4개 영상 첫 접촉 프레임 및 대상 확인. 180227 중복 Box, 제외 사유 대조. track2_review_approved.jsonl에 실제 검수자 기록. 혜승님에게 위치 전달.

AWS에서 PM 작업 폴더 준비:

```bash
git clone --single-branch --branch release/final-20261210 https://github.com/Spatzlyn/262RCOSE45700.git ~/team1-pm-1210
cd ~/team1-pm-1210
git switch -c work/pm-final-1210
export FINAL=/data/aihub_71784/final_1210
ls "$FINAL/test_review_taemun.jsonl" "$FINAL/test_review_yookyung.jsonl"
python3 -m backend.tools.approve_instance_reviews \
  --review-a "$FINAL/test_review_taemun.jsonl" --review-b "$FINAL/test_review_yookyung.jsonl" compare \
  --out "$FINAL/review_differences.jsonl" --decisions-template "$FINAL/decisions_template.jsonl"
```

- [ ] 태문님과 review_differences.jsonl의 상태/개수/IoU 변화 확인. 실제 사진과 두 사람의 답을 나란히 비교. 모호하면 가이드 기준대로 결정하고 사유 설명. 기존 독립본을 수정하지 않기.
- [ ] 합의 결과를 빈 HTML에서 본인의 독립 답안 불러오기 → 불일치 장면 및 도형 수정 → 최종 저장 → consensus.jsonl로 별도 업로드.
- [ ] 결정 파일 복사 후 장면별 판단 사유 입력. 실제 모든 확정 instance가 확인된 장면만 all_definite_instances_checked=true. 모든 Polygon 시각 검수된 경우만 all_polygons_reviewed=true, 일부이면 polygon_reviewed_ids에 확인한 정확한 ID. 모호한 geometry를 포함시키지 않기.

```bash
cp "$FINAL/decisions_template.jsonl" "$FINAL/decisions.jsonl"
nano "$FINAL/decisions.jsonl"
python3 -m backend.tools.approve_instance_reviews \
  --review-a "$FINAL/test_review_taemun.jsonl" --review-b "$FINAL/test_review_yookyung.jsonl" approve \
  --consensus "$FINAL/consensus.jsonl" --decisions "$FINAL/decisions.jsonl" \
  --items "$FINAL/selection/items_proposed.jsonl" \
  --version v12-core-instance-reviewed-20261210 --out "$FINAL/references_approved.jsonl"
```

decisions.jsonl 예시(실제 판정에 맞게 수정, 가짜 승인 금지):

```json
{"item_id":"실제 item_id","all_definite_instances_checked":true,"all_polygons_reviewed":false,"polygon_reviewed_ids":[],"note":"두 검수본의 R1 2개가 일치. R3 측방 근거 경계를 함께 확인하여 합의 도형 수정."}
```

- [ ] 명령 성공 시 references_approved.jsonl, 두 독립 파일, split_approved.json 경로를 혜승님에게 전달. 오류 시 실제 검수 수정 후 새 파일 사용. 승인 못 하는 장면 모델 실행 전 교체/제외, 새 split/version으로 기록. Test 정답을 경흠님에게 제공하지 않음.
- [ ] 혜승님의 freeze scope, 10~12 실제 n, positive support, 해시 확인. 전체 schema freeze는 false가 정상.

## 3. 12/9 실제 결과 PM 검산

- [ ] 혜승님에게 track1_comparison.json, track2_report.json과 actual Run IDs 받기. 두 모델이 각각 실제 서로 다른 checkpoint인지, 동일 test manifest/hash·prompt·decoding·양자화인지 확인.
- [ ] 여러 관계가 있는 대표 장면 하나에서 사람이 표본 검산. 정답/검출/누락 각각, 근접도 가중, Strict Pass, IoU 샘플 확인.
- [ ] 보행자·차량·가림 등 모델별 취약점 설명. 표본 크기와 분모 명시. 낮은 점수/모델 차이가 없다는 결과도 유지.
- [ ] Track 2: 28개 요청 중 실제 eligible n, 최초 충돌·후보 ID·직접 위치 IoU, 단순 largest baseline 대비 해석. 기존 4개 Dev 영상, 실제 미래 궤적 예측 주장 금지.
- [ ] 연오님의 비교 화면과 API JSON의 실제 숫자 일치. 영상 재생/이동 확인. 실제 사진/Polygon/Box/누락 위치가 즉시 이해되는 대표 화면으로 시연 선정.

## 4. 최종 통합 및 제출 (12/10)

- [ ] 각 담당자가 work/data-final-1210, work/model-final-1210, work/backend-final-1210, work/frontend-final-1210에 코드/승인된 요약 push했는지 확인. raw 데이터·비밀키·private GT 미포함.
- [ ] 현재 local PM branch에 최종 피드백/제출 요약 작성 후 commit. 모든 팀 branch의 diff 검토, 충돌 확인 후 공동 release로 순서대로 통합.

```bash
git fetch origin
git branch -r
git status --short
git add docs/final/2026-12-06/pm_result.md
git commit -m "Finalize PM summary and release evidence"
git switch release/final-20261210
git pull --ff-only origin release/final-20261210
git merge --no-ff origin/work/data-final-1210
git merge --no-ff origin/work/model-final-1210
git merge --no-ff origin/work/backend-final-1210
git merge --no-ff origin/work/frontend-final-1210
git merge --no-ff work/pm-final-1210
python3 -m unittest -v backend.tests.test_final_instances backend.tests.test_1203_independent_training
```

각 브랜치가 실제 push되었을 때만 병합. 충돌시 관련 담당자와 확인. 임의 강제 push 금지. 전체 repo test, 서버 actual API, 시연 검증 후 git push origin release/final-20261210. 최종 결과와 오류/제외 사유 요약 및 실행 가이드, 승인된 재현 산출물을 README에 연결.

- [ ] 최종 발표/포스터: 목표 및 기존 벤치마크 차별 → 1·2차/마지막 피드백 반영 → 데이터·평가 명세 → 비교 결과 및 취약점 → Track 2 → 실제 플랫폼 시연 → 산출물·한계. 기존 카카오 템플릿. 실제 완성 수치만 채우기.
- [ ] 보고서·최종 기술 명세서의 12/4 개정 내용 및 실행 방법, 평가 범위 업데이트. 포스터/발표 수치와 API 일치. 전체 기술 명세는 입력, 출력, 판정, 예외·검증 중심.
- [ ] 21시까지 최종 검증 및 제출 파일 준비, 23:59 이전 완료. 실제 AWS 미실행 기능/GT 미승인/모델 미실행은 명확하게 기록.
