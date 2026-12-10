# Team 1 · 한국 생활도로 VLM 평가 벤치마크

> [12/10 추가 실험 최종 결과와 담당별 인계](benchmark_expand/validation/FINAL_1210.md) · 사진 104장과 사고 5건 12시점 검산 완료. [집계 JSON](benchmark_expand/validation/final_metrics.json) · [재현 코드](benchmark_expand/validation/audit_final.py). 아래 과거 진행 기록보다 우선합니다.

> [12/10 신규 Test 12장 합의 GT 및 백엔드 인계](docs/final/2026-12-10/box12/AGREED.md) · 상태 36개, 위치 평가 대상 32개. 아래 개별 근거 미합의 표시는 이전 기록입니다.

> [12/10 Track 2 검토 확정 및 실행 순서](docs/final/2026-12-06/TRACK2_CONFIRMED_1210.md) · 8개 영상 20시점. 아래 이전 후보 수보다 우선한다.

> [12/09 후속 결정](docs/final/2026-12-06/PM_APPROVAL_1209.md) · 신규 12장 핵심 상태 36개 PM 승인. 개별 근거 승인 및 서버 고정 여부는 별도 확인. Track 2 미등록 원천 라벨 점검 명령 포함. 아래 기록보다 이 결정을 우선한다.

> [12/09 통합 결과와 남은 인계 순서](docs/final/2026-12-06/STATUS_1209.md)를 먼저 확인하세요. 신규 12장 1차 검토, 두 모델 개발 실험, 영상 재추론 및 비교 화면 통합까지 진행했습니다. 아래 일정과 실험 대기 표시는 이전 기록입니다.

2026-12-07 PM 정리 기준본 (`release/final-20261210`). 12/04 카카오 최종 멘토링 이후 개별 관계 채점, 누락·근접도 가중, 유형별 통계, 동일 Test 사전학습 VLM 비교를 구현했다. 신규 독립 Test GT 및 실제 GPU 결과는 인계 대기이며, 아래 12/02~03 수치는 과거 개발 결과로 보존한다. 기존 `main`, 역할별 브랜치 및 `release/final-20261202`는 그대로 보존한다.

## 최신 제출 준비

| 자료 | 내용 |
|---|---|
| [PM 최종 보고서](docs/final/2026-12-06/pm_result.md) | 12/04 피드백부터 12/07 실제 증거·남은 항목까지 |
| [개별 평가 계약 v1.2](docs/final/2026-12-06/INSTANCE_CONTRACT.md) | R1/R2/R3 instance Box IoU, FN 가중, 통계, 동일 Test 비교 |
| [공동 시작 가이드](docs/final/2026-12-06/README.md) | 역할별 진행 순서, 명령어 및 검증 |
| [PM 검산 및 최종 통합](docs/final/2026-12-06/SUBMISSION_GUIDE.md) | 결과 검산 도구와 안전한 인계·통합·제출 절차 |
| [v1.2 개정 부속 기술 명세 PDF](docs/final/2026-12-06/T1_SRS_v1.2_Addendum.pdf) · [LaTeX](docs/final/2026-12-06/T1_SRS_v1.2_Addendum.tex) | 12/04 이후 신규 요구사항 및 인수 조건 |
| [최종 포스터 초안 PDF](docs/final/2026-12-06/Team1_Final_Poster_Draft.pdf) · [LaTeX](docs/final/2026-12-06/Team1_Final_Poster_Draft.tex) | A1 가로형, 실험 결과 도착 후 신규 수치 갱신 |
| [최종 발표자료 초안](https://chatgpt.com/space/page_c2712c81a6a88191bc0f1204932c0012) · [발표 대본](docs/final/2026-12-06/PRESENTATION_SCRIPT_1210.md) | 기존 카카오 템플릿에 개별 평가/최종 결과 반영 구조 추가 |

## 제출 자료 (처음 보는 경우 이 순서대로)

| 자료 | 내용 |
|---|---|
| [최종 산출물·현황 보고서](docs/final/2026-12-02/PROJECT_STATUS.md) | 프로젝트 기여점, Track 1/2 결과, 구현·검수 범위, 실험 해석, 남은 일정 |
| [진행 이력·피드백 반영](docs/final/2026-12-02/PROGRESS.md) | 초기 명세부터 11/20 개정·11/27 중간 발표·12/02 통합까지의 변경 근거 |
| [기술 명세서 v1.1 (12/03 PDF)](docs/benchmark/Team1_Road_VLM_Technical_Spec_v1.1_LaTeX.pdf) · [LaTeX 원본](docs/benchmark/Team1_Road_VLM_Technical_Spec_v1.1_LaTeX.tex) | 최신 통합 기술 명세: 요구사항 ID, 판정·출력·채점 계약, API/UI, 인수 테스트 및 구현 현황 |
| [v1.1 개정 검토안](pm/SPEC_v11.md) · [현행 평가 계약](docs/final/2026-12-02/EVALUATION_CONTRACT.md) | R1–R3 및 보조 속성, 채점 게이트, 데이터·Run 계약, 최신 수정 사항의 구현 근거 |
| [재현·실행 가이드](docs/final/2026-12-02/REPRODUCE.md) | CPU 테스트, 실제 저장 Run 조회, Track 2 v2 실행 절차, 원천 데이터 조건 |
| [결과 파일](docs/final/2026-12-02/) | 실제 저장 Run 재평가 JSON·CSV, 데이터 및 Polygon 검증, 브라우저 검증, 검수 양식 |
| [최종 실험 계획](docs/final/2026-12-02/final_experiment_protocol.md) · [포스터 원고 초안](docs/final/2026-12-02/POSTER_DRAFT.md) | 독립 Test·Base/Tuned 비교 조건 및 포스터에 사용할 현재 결과. 최종 수치는 검증 후 갱신 |
| [12/03 후속 작업 및 실행 가이드](docs/final/2026-12-03/NEXT_STEPS.md) | 추가 3장 상태 판정 등록, Dev 12장 분리, 신규 독립 split/검수 도구, QLoRA 학습 입력·실행 코드 및 잔여 게이트 |

## 프로젝트 범위

| Track | 평가 목표 | 현재 범위 |
|---|---|---|
| 1 · 공간 관계 이해 | 생활도로 이미지에서 진행 공간, 점유·연결부·가림 및 보조 속성을 평가 | 상태 판정 합의 9장·7개 필드, 기존 모델 재추론·채점은 6장, F1–F5 조회 |
| 2 · 미래 위험 대상 예측 | 사고 전 영상의 판단 시점에서 위험 관련 보행자 식별·위치 특정 | 4개 사고 영상, 28개 판단 시점, 기존 출력 56개 검증·진단, v2 실행 코드 및 화면 |
| 3 · 자차 움직임 | 실제 자차 움직임에 관한 추가 주행 판단 검증 | 후속 연구 범위. 이번 제출 기준본의 실험 결과 없음 |

## 역할별 작업 및 코드

| 담당 | 주요 위치 |
|---|---|
| 윤유경 · PM | [pm/](pm/), [기술 명세서](docs/benchmark/Team1_Road_VLM_Technical_Spec_v1.1_LaTeX.pdf), [최종 통합 문서](docs/final/2026-12-02/) |
| 한태문 · 데이터 | [data_handoff/](data_handoff/), [Pilot 6 합의 GT](data_handoff/pilot6/), [추가 3장 검토](data_handoff/pilot3/), [Track 2 후보](data_handoff/track2/), [v1.1 초기 데이터](data_v11/) |
| 하경흠 · 모델 | [ai_model/](ai_model/), [Track 1 실험](ai_model/track1/), [Track 2 실험 및 runner](ai_model/track2/), [기존 추론 패키지](ai_model/inference/) |
| 문혜승 · 백엔드 | [backend/](backend/), [저장 Run](backend/store/), [평가 기록](docs/backend/), [채점 도구](backend/tools/) |
| 고연오 · 프론트 | [frontend/](frontend/), [통합 Viewer](frontend/f3-f5/app.html), [템플릿](frontend/f3-f5/template.html) |

## 현재 확인된 핵심 수치

| 항목 | 수치·상태 |
|---|---|
| Track 1 | 9장 합의 상태 GT, 63개 승인 판정 필드. 기존 6장 Rev6 첫 응답 형식 6/6, 판정 일치 23/42 (54.8%). 추가 3장 미추론. 독립 Test 성능 아님 |
| Track 2 | 4개 영상·28개 시점, 모델 제출 원문 해시 56/56 일치. Draft 진단에서 대상 16/28, 모델 직접 위치 mIoU 0. 공식 점수 N/A |
| 데이터 준비 | 원천 이미지 해시 12/12 확인, 11개 Source Group. 기존 후보 전체 Dev 12장, Train 0·독립 Test 0. 원천 Polygon 111개 중 95개 위상 검사 통과, 사람 검수 0개 |
| 통합 검증 | 자동화 테스트 67개 통과 + 로컬 API–브라우저 4개 시나리오 통과 (Track 2 실제 영상 재생 제외) |

현재 자료는 개발 Pilot과 Draft 진단의 보고서다. 12/04 피드백에 따라 최종에는 서로 다른 사전학습 VLM의 독립 Test 비교를 우선하고 Base/Tuned 학습은 후순위로 정했다. 완전한 GT, 독립 Test, Track 2 실제 충돌 검수 및 GPU v2 재추론은 아직 확인되지 않았다. [수치별 해석 및 최신 상태](docs/final/2026-12-06/pm_result.md) 참고.

## 로컬 실행

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements-dev.txt -r docs/final/2026-12-02/requirements-qa.txt
python -m pytest -q backend/tests ai_model/track2/test_run_track2_v2.py ai_model/inference/tests/test_package.py
# 팀의 승인된 원천 이미지 경로를 지정 (원본 없는 경우 사진 표시 제외)
export IMAGE_ROOT=/data/aihub_71784/images
export BOOTSTRAP_B=20
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8888
```

`frontend/f3-f5/app.html`을 열어 API `http://localhost:8888`에 연결한다. 실제 저장 Run `v11_a_rev6_pilot6` 및 Track 2 `t2_pilot28_gemma_base`를 조회할 수 있다. 신규 실행·검수·등록은 별도 Store 복제본에서 진행하며 원본 Run을 덮어쓰지 않는다. [전체 재현 안내](docs/final/2026-12-02/REPRODUCE.md).

## 이전 자료 (역사적 버전)

- [초기 발표](docs/presentations/Kakao_VLM_Benchmark_Initial_Results.pdf), [v1.0 명세 PDF](docs/benchmark/Kakao_Road_VLM_Benchmark_Spec_Final.pdf), [11/20 카카오 발표](docs/mentoring/2026-11-20/Team1_Kakao_Mentoring_2026-11-20.pdf), [11/20 당시 인수인계](README_v11_HANDOFF.md).
- [기존 벤치마크 코드](benchmark/), [이전 실험·모델 기록](docs/model/). 과거 문서의 당시 미완료 표시는 최신 진행 보고서와 구분한다.
- 원본 AI Hub 이미지·영상·라벨, 비공개 독립 검토 답안, 모델 가중치, 인증 정보 및 캐시는 새로 커밋하지 않았다. 승인된 팀 저장소에서만 원본에 접근한다.
