# 한국 생활도로 VLM 평가 벤치마크

고려대학교 실전SW프로젝트 Team 1 · 카카오모빌리티 연계 · 2026.12.11 기준

모델이 장면의 위험 요소를 맞혔을 때 어떤 대상과 위치를 근거로 삼았는지 확인할 수 있도록 만든 평가 도구입니다. 
Track1에서는 같은 이미지(상황)에 대한 서로 다른 모델의 누락 및 오탐율을 확인할 수 있도록 했으며,Track2에서는 사고 영상에서의 위험 대상 선택과 위치 예측을 평가할 수 있도록 했습니다.

## 제출 자료

1. [최종 보고서](submission/FinalReport.pdf) · 목표, 멘토링 반영, 역할, 결과 및 한계
2. [기술 명세서 1.3](submission/Specification.pdf) · 입력·검수·채점·인수 기준. [기본 명세](docs/benchmark/Team1_Road_VLM_Technical_Spec_v1.1_LaTeX.pdf)와 [개별 평가 계약](docs/final/2026-12-06/INSTANCE_CONTRACT.md)을 함께 적용합니다.
3. [설치·검증·시연 순서](submission/README.md) · 영상과 캡처는 제한 배포 제출 묶음에 포함
4. [실험 결과와 검토 일치율](benchmark_expand/validation/FINAL_1210.md) · [집계 JSON](benchmark_expand/validation/final_metrics.json) · [최종 원인 분석](benchmark_expand/diagnosis/README.md)
5. [포스터 구성안](submission/PosterPlan.pdf) · 12월 18일 발표 준비용

## 결과를 읽는 기준

| 화면 | 평가 단위 | 확인할 점 |
|---|---|---|
| 12장 개별 평가 | 상태 36개, 위치 평가 가능 32개 장면·관계 조합 | 누락과 오탐, 비교 제한 사유. 총점 N/A |
| 추가 검증 사진 | 신규 104장, 312문항 | 수정 첫 응답 Gemma 4 235개, Gemma 3 195개 정답. 항상 있음 기준도 235개 |
| 추가 검증 영상 | 다른 환경 사고 5건 12시점 | 두 조건 모두 선택 12/12. 구조 정리 후 위치는 단일 4/12, 연속 0/12 |
| 운영 영상 | expansion20, 사고 8건 20시점 | 선택 15/20, 직접 위치 0/20. 수정 실험과 구분 |

개발 99장과 신규 104장을 합쳐 상태 평가 사진은 203장입니다. 영상은 개발·추가 합계 13건 32시점입니다. 상세 12장 및 반복 추론은 이 규모에 더하지 않습니다. 원천 데이터와 모델 가중치는 별도 접근이 필요합니다.

## 구현과 이력

| 담당 | 코드 및 기록 |
|---|---|
| 윤유경 · PM | [설계·추가 실험](benchmark_expand/) · [검산](benchmark_expand/validation/audit_final.py) |
| 한태문 · 데이터 | [검토 인계](data_handoff/) · [상세 합의 기록](docs/final/2026-12-10/box12/AGREED.md) |
| 하경흠 · 모델 | [추론 코드](ai_model/) · [실험 기록](docs/final/2026-12-06/model_result.md) |
| 문혜승 · 백엔드 | [채점·API](backend/) · [배포 기록](docs/final/2026-12-06/backend_result.md) |
| 고연오 · 프론트엔드 | [화면](frontend/f3-f5/) · [검증 기록](docs/final/2026-12-06/frontend_result.md) |

[이전 README와 진행 이력](HISTORY_1210.md)에는 당시 계획, 검토 대기 및 구버전 수치가 남아 있습니다. 최종 범위는 이 페이지와 제출판 문서를 우선합니다.
