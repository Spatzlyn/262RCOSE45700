# 프론트엔드 결과 기록 · 고연오

기준 브랜치 `release/final-20261210`(`eb9b881`) → `work/frontend-final-1210`. 비밀(키·PEM·서버 주소) 미기재.

## 1. 12/07 완료 (기존 API 기준 화면 인수)

| 항목 | 결과 |
|---|---|
| `instances.html` 재구성 | app.html과 같은 디자인으로 정리. 표 위주 → 막대·사진 위주. API 계약(`/api/instances/runs`, `/compare`) 변경 없음 |
| 두 Run 비교 | 상단 Run A/B 선택 → 비교. `comparable=false`면 사유(한글) 표시, 점수 차이 숨김 |
| 종합 점수 | 종합 / 상태 정확도 / 가중 F2 평균 / Strict Pass / 요청 수. 미산출이면 `composite_blockers` 한글 사유 |
| 관계별 TP/FN/FP | R1~R3 막대(검출 초록·누락 빨강·오검출 주황) + 정답 수·Recall·Precision·가중 F2. 정답 0이면 N/A |
| 유형·근접도·크기별 | 탭 전환, A/B Recall 막대 + TP/정답. 근접도는 "이미지상 접지 y, 실제 거리 아님" 표시 |
| 장면 오류 | 같은 장면을 A/B 나란히. D 파란 다각형, 정답 실선·모델 Box 점선, TP/FN/FP 색. Box 또는 목록 클릭 시 **양쪽 모델의 같은 정답을 함께 강조**. 장면 칩은 누락·오검출 많은 순 + A/B Strict 표시. 관계 R1/R2/R3 필터 |
| 사진 실패 | "사진을 불러오지 못했어요 + item_id" 표시 |
| 기타 | 검수 Polygon(`polygon_reviewed=true`)만 실선 Polygon으로 그림. "Box IoU 채점, Polygon IoU 아님" 명시. 좁은 화면(390px) 1열 |
| 기존 Run N/A 확인 | 로컬 API(`release/final-20261210` 백엔드)에서 `v11_a_rev6_pilot6` vs `v11_b_9895a83702` → 둘 다 "새 독립 Test 첫 응답 Run이 아님", 비교 불가 사유 2개 정상 표시 |
| API 실패 | "API에 연결하지 못했어요 + 주소 + 터널 확인" 표시 |
| app.html | `template.html` 기준으로 재생성. PM이 app.html에 직접 넣은 "개별 관계 평가 ↗" 링크·제외 사유 번역을 template에 반영. Track 2 사유 번역 6개 추가, 기본 Run을 첫 응답/공식 Run(`final_*`) 우선 선택 |
| 회귀 | 로컬 API로 F1~F5·T2 화면 캡처 정상 (원본 사진·영상 없어 사진·영상 제외) |

TP/FN/FP 오버레이·강조는 테스트 파일(`backend/tests/test_final_instances.py`)의 합성 fixture를 브라우저 테스트에서만 주입해 확인함. 화면 코드나 저장소에 가짜 결과를 넣지 않았음.

## 2. 남은 확인 (실제 API·결과 필요)

- [ ] staging API(8890) 터널 연결 후 `final_t1_model_a` vs `final_t1_model_b` 비교, `comparable=true`·분모 확인
- [ ] 실제 다중 관계 장면에서 사진 로딩·오버레이 위치 확인
- [ ] Track 2 `final_t2_v2` 선택, H.264 영상 재생·seek(Range 206)·판단 시점 이동, 평가 대상/제외 구분
- [ ] 시연 녹화(1~2분), 캡처 4~6장 → 12/10 12시까지 PM 전달

## 3. 실제 확인 기록 (12/09~10 채움)

| 날짜 | API | Run ID | 확인한 장면 | 영상·seek | 문제 |
|---|---|---|---|---|---|
| | | | | | |
