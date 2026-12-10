> [신규 데이터 구축·검수·평가 절차](../../../benchmark_expand/README.md) · 생성 목표와 실제 승인 수량을 구분합니다.
> [12/10 실측 결과와 해석](RESULTS_1210.md) · 아래 실험 대기 기록보다 우선합니다.
> [Track 1 후속 실험 실행 및 해석](FOLLOWUP.md) · 기존 결과와 분리해 기록합니다.

# 12/10 마무리 공동 작업본

> [12/10 카카오 피드백 반영 · 두 모델 비교와 조기 판단 실행 순서](KAKAO_CLOSE.md)를 우선 적용합니다.
> [12/10 Track 2 검토 확정 및 실행 순서](TRACK2_CONFIRMED_1210.md) · 8개 영상 20시점. 아래 이전 후보 수보다 우선한다.

> [12/09 통합 결과와 남은 인계 순서](STATUS_1209.md)를 먼저 확인하세요. 신규 12장 1차 검토, 두 모델 개발 실험, 영상 재추론 및 비교 화면 통합까지 진행했습니다. 아래 일정과 실험 대기 표시는 이전 기록입니다.

12/04 카카오 피드백 반영. 기준 브랜치 release/final-20261202 (bc3ec5d)를 보존하고 새 release/final-20261210에서 작업한다. 이 브랜치는 **구현 준비 완료본**이며 실험 완료 제출본이 아니다.

## 우선 작업

- Track 1: 같은 독립 Test에서 서로 다른 사전학습 VLM 비교, 개별 R1/R2/R3 관계의 검출·누락·오검출, 근접도 가중치, 유형/크기별 취약점 및 시각화.
- Track 2: 기존 4개 사고 영상 / 28개 판단 시점의 최초 충돌과 대상 보행자 검수, 실제 v2 첫 응답 기반 재추론·채점·영상 재생. 기존 네 영상은 Dev 진단용이다.
- 기존 v1.1 상태 평가, historical Run, full-schema freeze 조건은 보존. 신규 범위는 core relation instances only; 대응 및 전체 객체 전수 검수가 되지 않으면 full-schema 공식 점수 N/A.
- 멘토 조언대로 QLoRA 신규 학습 및 Track 3는 후순위. 성능 향상을 보장하지 않으며 데이터 부족/저성능도 결과로 남김.

## 구현 파일 및 공통 계약

12/07 PM 산출물: [최종 보고서](pm_result.md) · [기술 명세 v1.2 부속 PDF](T1_SRS_v1.2_Addendum.pdf) · [포스터 초안 PDF](Team1_Final_Poster_Draft.pdf) · [발표 및 대본](PRESENTATION_SCRIPT_1210.md) · [제출 및 검산 가이드](SUBMISSION_GUIDE.md). 신규 결과 인계 후 수치와 시연을 갱신한다. 순수 CPU 회귀 63 passed / 1 skipped 확인.

[검증 기록](VERIFICATION.md) — CPU 60 passed, 기존 실제 Dev 이미지 3/3 hash, synthetic 영상 검수 도구·결정 프레임 생성 확인. 실제 AWS/GPU 및 브라우저 통합은 각 담당자 인수 범위.

| 산출물 | 위치 |
|---|---|
| 개별 관계 평가 규칙 | [INSTANCE_CONTRACT.md](INSTANCE_CONTRACT.md) |
| Track 1 독립 후보 추출(Train 0 허용) | `backend/tools/prepare_independent_track1.py` |
| 사진 검수 도구 | `backend/tools/build_instance_review.py`, `data_v11/instance_review_template.html` |
| 두 검수본 대조 및 승인 | `backend/tools/approve_instance_reviews.py` |
| 후보 등록, 범위별 freeze, 입력 manifest, Run 등록 | `backend/tools/final_track1.py` |
| 실제 모델 비교 runner | `ai_model/track1/run_final_comparison.py` (CPU 입력 검증 가능; GPU 호환 확인 필요) |
| 개별 관계 채점, API | `backend/scorer/v11/instances.py`, `backend/app/instance_api.py` |
| 모델 비교 및 오류 화면 | `frontend/f3-f5/instances.html` (기존 app.html에서 이동 가능) |
| Track 2 사람 검수 도구 | `backend/tools/build_track2_review.py`, `data_v11/track2_review_template.html` |
| Track 2 원본 decision frame 재구축 | `backend/tools/prepare_track2_frames.py` |
| Track 2 실제 runner | `ai_model/track2/run_track2_v2.py` (기존 v2 보존) |
| CPU 검증 | `backend/tests/test_final_instances.py` |

## 작업 순서 및 인계

1. Data와 PM: 신규 촬영 후보 선택, 별도 독립 검수 및 합의. 원본 사진/영상/GT와 미합의 기록은 승인된 AWS 경로에 보관.
2. Backend: 원본 Store 백업 후 신규 복제본 준비. 승인 선택과 GT를 dry-run 후 등록, core instance Test freeze 및 input-only manifest 발행.
3. Model: 기존 Dev 3장으로 두 체크포인트 GPU 호환 확인 → 동일 프롬프트, 첫 응답 조건으로 freeze된 Test 실행. Track 2는 GT와 독립적으로 28개 입력 검증 및 실행.
4. Backend: 두 Run 등록, /api/instances/compare와 Track 2 실제 채점 결과 제공. 모든 실패/제외 분모 보존.
5. Frontend: actual Run/영상/이미지 API 연결, 결과와 표시를 검증. PM이 모든 파일과 실제 결과를 대조 후 통합.

### 개인 작업 안내

- [한태문 · 데이터](DATA.md)
- [하경흠 · 모델](MODEL.md)
- [문혜승 · 백엔드](BACKEND.md)
- [고연오 · 프론트엔드](FRONTEND.md)
- [윤유경 · PM](PM.md)

모든 작업자는 원본 브랜치를 덮어쓰지 말고 위 자료에 설명된 개인 work 브랜치를 사용한다. 실제 GT와 모델 결과가 아직 없으므로 숫자나 검수 완료 상태를 임의 생성하지 않는다.
