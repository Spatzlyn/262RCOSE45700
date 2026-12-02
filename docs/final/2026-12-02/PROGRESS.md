# 진행 이력 및 설계 변경 · 2026-12-02

## 1. 프로젝트 발전 과정

| 시기 | 작업 및 판단 근거 | 산출물·후속 |
|---|---|---|
| 11/06 초기 발표 | 국내 생활도로의 객체·공간 관계·안전 대응을 VLM 평가 문제로 정의. 기존 주행 벤치마크와의 비교, 실제 도로 사례에 근거한 기준의 명확화 필요 | [초기 발표](../../presentations/Kakao_VLM_Benchmark_Initial_Results.pdf), [v1.0 명세](../../benchmark/Kakao_Road_VLM_Benchmark_Spec_Final.pdf) |
| 11/13–16 Pilot 착수 | AI Hub 생활도로 자료 AWS 저장, K/V 이미지·라벨 분리. 데이터 담당이 공통 6장 선정, 모델 Base 추론, backend API와 frontend F1–F5 개발 | [기존 모델 결과](../../model/pilot_1115/), [초기 데이터 문서](../../data/pilot_1115/) |
| 11/16–20 명세·평가 재설계 | R1 점유와 R4 통행공간 점유/폭 제약이 겹치는 문제, 연결부·가림 범위의 모호함을 해결하기 위해 R1–R3 관계와 병목 등 보조 4개를 분리. 학생·멘토 피드백에 따라 직관적인 용어, 판정 근거와 예시, 벤치마크 차별점 구체화 | [용어·벤치마크 정리](../../mentoring/1120-terminology-and-benchmarks.md), [v1.1 기술 명세](../../../pm/SPEC_v11.md), [11/20 자료](../../mentoring/2026-11-20/) |
| 11/20 카카오 멘토링 이후 | 현재 공간 이해와 미래 위험 예측은 다른 문제로 분리. 코드 스키마, prompt, 데이터 정답, score를 동일 버전으로 정렬하고 단순히 추론 성공만 성과로 집계하지 않도록 함 | [기존 11/20 통합 기록](../../../README_v11_HANDOFF.md) |
| 11/24–25 GT 및 확장 | 공통 6장 검토자 판정 차이 합의, 7개 필드 승인. 추가 3장 검토, AI Hub 교통사고 영상 4건과 동일 사고 묶음 정리, 28개 판단 시점과 후보 번호 생성 | [공통 6장](../../../data_handoff/pilot6/), [추가 3장](../../../data_handoff/pilot3/), [Track 2 후보](../../../data_handoff/track2/) |
| 11/25–26 모델·채점 연동 | v1.1 A/B 원시 형식 실패 확인 → 형식 및 근거 ID 보완 후 Rev6 6장 재추론. Track 2 28시점 선택·좌표 출력 등록. Draft와 공식 점수 채점 제외 분리 | [Track 1 A/B](../../backend/v11_ab_scoring_20261125/), [Rev6](../../backend/v11_rev6_scoring_20261126/), [Track 2 진단](../../backend/track2_scoring_20261126/) |
| 11/27 중간 발표 및 이후 검토 | 객체 윤곽 Polygon의 필요성을 원천 segmentation과 연결. 평가 데이터 수량 목표와 개발 Pilot 검증 달성도를 분리. 낮은 Track 2 위치 성능의 원인과 기준선을 우선 조사하고, 독립 평가와 Base/Tuned 재현 가능한 비교를 최종 목표로 유지 | [현행 평가 계약](EVALUATION_CONTRACT.md), [검증 결과](PROJECT_STATUS.md), [최종 실험 계획](final_experiment_protocol.md) |
| 12/02 통합 | 팀 최신 코드 병합, 실제 저장 결과 재채점·원문 해시 대조, 프레임 정렬 수정, 최초 응답 공식 점수 게이트, Polygon QA, 프론트 제외 사유 연결. 발표 결과와 남은 작업을 분리한 통합 제출 기준본 생성 | [재현 가이드](REPRODUCE.md), [포스터 초안](POSTER_DRAFT.md), [결과](./) |

## 2. 요구사항과 구현 상태

| 검토 항목 | 반영한 내용 | 아직 필요한 검증 |
|---|---|---|
| 기존 해외 벤치마크와 차별점 | 생활도로 연결부, 가림, 점유의 근거를 구체화하고 통합 평가 화면 제공 | 외부 모델 또는 벤치마크와 동일 조건의 정량 비교는 미실행 |
| R1/R4 중복·동시 충족 | R4의 병목을 보조 속성으로 분리, R1과 병목의 성립 기준 독립. R2 공간과 이용자 분리, R3 전방·측방 구분 | 추가 사례 및 검토자 간 일치로 기준 검증 |
| Polygon | D Polygon 표시, 원본 객체 segmentation을 보존하는 변환/위상 검증 | 16개 위상 오류 및 객체 제외 근거 검수, 공식 객체 Polygon 점수 구현·검증 |
| 정답 신뢰도 | 6장×7필드 합의, 미검수 상태와 공식 점수 분리, Source Group 식별 | 완전한 GT, 신규 독립 그룹 split·freeze |
| 모델 평가 | 고정 프롬프트 v1.1 A/B 및 Rev6 원시 결과 보존, 형식과 의미 일치 별도 산출 | 독립 Test, 실제 QLoRA 모델 비교 |
| Track 2 예측 | 사고 영상 4건·28시점, 실제 예측·진단 점수, exact-frame runner와 후보 기준선 | 충돌 최초 프레임/대상 검수, 실제 영상 v2 재실행, Negative 및 선행시간 평가 |
| 플랫폼 | API/Docker 개발, Run 버전·정답 상태, F1–F5/T2 조회, 67개 CPU 테스트 | 운영 배포·GPU·원본 영상 재생 재검증 |

## 3. 병합 기준 (모든 원 브랜치 보존)

| 원본 | 기준 commit |
|---|---|
| main | `42a16024033db9acd79931f3b142d3a246cb2bac` |
| [kakao1120_revision](https://github.com/Spatzlyn/262RCOSE45700/tree/kakao1120_revision) | `5a5e96223b88beacc3133a8340be947e6962d5b4` |
| [work/pilot-gt-review](https://github.com/Spatzlyn/262RCOSE45700/tree/work/pilot-gt-review) | `619ff69698923d00ce59f7cc11e6943cb9d2a13d` |
| [work/backend-1125](https://github.com/Spatzlyn/262RCOSE45700/tree/work/backend-1125) | `0244df5e176ad79e72b842d217655ad9b8b03aee` |
| [work/frontend-1125](https://github.com/Spatzlyn/262RCOSE45700/tree/work/frontend-1125) | `7d7cb116d5d6e593fa4f538a94c60f8b2142062c` |
| [work/model-ab-1123](https://github.com/Spatzlyn/262RCOSE45700/tree/work/model-ab-1123) | `6ed56dc607f31a0a3eb6c72547de154300bbe1dc` |

위 6개 commit 모두 통합 브랜치의 ancestor임을 확인했다. 과거 `dry_run_v1`의 학습 smoke test는 [고정 commit](https://github.com/Spatzlyn/262RCOSE45700/tree/ef1ed254d4bbcb15d66c0ec96a02861ef1e7c681)에서 별도 참고한다. 이전 원천 데이터 작업·독립 검토 기록·비공개 답안은 기존 관리 위치를 유지하며 신규 복제하지 않는다. 새로운 실행은 이 통합 브랜치를 기준으로 별도 Run ID와 결과를 추가한다.
