# DSIK | 한국형 생활도로 VLM 평가 벤치마크

[DSIK 시연 바로 열기](https://dsik-korea-demo.spatz.chatgpt.site/) · [최종 발표 포스터](submission/DSIK_A0_Track2_262.pdf) · [오프라인 시연용 HTML 다운로드](https://github.com/Spatzlyn/262RCOSE45700/raw/refs/heads/main/frontend/prototype/DSIK_Preview.html)

Drive Safe in Korea는 한국 생활도로에서 자율주행 시각언어모델(VLM)의 상황 판단과 위치 인식 능력을 평가하는 벤치마크입니다. 고려대학교 실전SW프로젝트 1팀이 카카오모빌리티와 함께 진행한 산학 프로젝트입니다.

| 평가 항목 | 시연에서 확인할 내용 |
| --- | --- |
| Track 1 공간 관계 판단 | 통행제약, 돌발 출현 지점, 사각지대의 판정 결과와 모델이 표시한 대상 |
| Track 2 접촉 위험 보행자 식별 | 사고 전 영상에서 모델이 차량과 접촉할 보행자를 맞혔지만 현재 위치를 잘못 표시하거나 놓친 사례 |

## 문항별 비교

1. 평가 기록에서 ‘개발 사진 99건 비교’를 선택합니다.
2. ‘문항별 분석’에서 ‘통행제약’을 선택하고 판정 열의 ‘정답’ 또는 ‘오답’을 누릅니다.
3. 왼쪽의 검수 대상과 오른쪽의 모델 표시를 비교합니다. 사진을 클릭하면 양쪽의 같은 위치가 확대됩니다.

시연은 저장된 평가 결과를 사용하며 새 모델 추론을 실행하지 않습니다. 별도 예시에는 화면에 안내가 표시됩니다.

## 제출 자료와 실험 기록

- [최종 발표 포스터](submission/DSIK_A0_Track2_262.pdf)에는 생활도로 사진과 사고 영상을 이용한 평가 방법, 주요 결과와 추가 실험을 정리했습니다.
- [설치 및 실행 안내](submission/README.md)에서 채점 API를 실행하고 [개별 평가 화면](frontend/f3-f5/instances.html)과 연결하는 방법을 확인할 수 있습니다.
- [기술 명세서 v1.3](submission/Specification.pdf)은 [기본 명세 v1.1](docs/benchmark/Team1_Road_VLM_Technical_Spec_v1.1_LaTeX.pdf)과 [개별 평가 기준](docs/final/2026-12-06/INSTANCE_CONTRACT.md)을 바탕으로 입력, 채점 방식과 검증 조건을 설명합니다.
- [12월 11일 보고서](submission/FinalReport.pdf)와 [검증 결과](benchmark_expand/validation/FINAL_1210.md), [집계 파일](benchmark_expand/validation/final_metrics.json), [오류 분석](benchmark_expand/diagnosis/README.md)은 발표 전 검증에 사용한 자료입니다.
- 추가 실험에서는 [사진 속 보행자의 유무와 위치](dsik_10k.py)를 평가하고, [사고 전 영상의 입력 조건](dsik_track2.py)에 따라 보행자 선택과 위치 예측이 어떻게 달라지는지 비교했습니다.

## 팀원별 작업

| 담당 | 코드 및 기록 |
|---|---|
| 윤유경 · PM | [기획·검수](pm/) · [추가 실험](benchmark_expand/) · [검산](benchmark_expand/validation/audit_final.py) |
| 한태문 · 데이터 | [검토 인계](data_handoff/) · [상세 합의 기록](docs/final/2026-12-10/box12/AGREED.md) |
| 하경흠 · 모델 | [추론 코드](ai_model/) · [실험 기록](docs/final/2026-12-06/model_result.md) |
| 문혜승 · 백엔드 | [채점·API](backend/) · [배포 기록](docs/final/2026-12-06/backend_result.md) |
| 고연오 · 프론트엔드 | [화면](frontend/f3-f5/) · [검증 기록](docs/final/2026-12-06/frontend_result.md) |

[프로젝트 진행 이력](HISTORY_1210.md) · [12월 11일 제출 당시 평가 범위](https://github.com/Spatzlyn/262RCOSE45700/blob/4f97997df138d791bd4539ae509accb11424732a/README.md)

평가에는 한국지능정보사회진흥원 사업으로 구축된 AI Hub 데이터를 활용했습니다. 원천 데이터와 모델 가중치는 별도 접근 권한이 필요합니다.
