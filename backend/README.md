# 백엔드 · 문혜승

2026-12-02 통합 기준. FastAPI의 Run 및 Reference 버전별 저장·조회, v1.0/v1.1 평가, 모델 실행 요청 및 Track 2 평가를 구현한다. 과거 운영 환경의 주소와 설정은 팀 내부 관리 자료를 참조한다. 제출 브랜치에 운영 접속 정보를 새로 공개하지 않는다.

| 구성 | 위치 |
|---|---|
| Report 및 Run API | [app/](app/) |
| 평가 규칙과 스키마 | [scorer/](scorer/) |
| 실제 모델 Run 및 정답 버전 | [store/](store/) |
| 데이터 검수·등록 및 재채점 | [tools/](tools/) |
| 자동 테스트 | [tests/](tests/) |
| 기존 모델 연동 | [worker/](worker/) |

공통 Pilot 6장(v1.1) 합의 관계·보조 판정 42개에 대한 기존 A/B와 Rev6 Run, Track 2 28개 시점 Run이 등록되어 있다. 12/02에는 Track 2 최초 응답 공식 채점 게이트, 프레임 정합성·요청 목록 검증 및 Polygon QA 도구를 추가했다. 통합 CPU 테스트 67개(백엔드 51개 포함) 통과. 실제 원천 영상 재생과 GPU 재추론은 별도의 팀 환경에서 확인 필요.

- [최신 결과 및 상태](../docs/final/2026-12-02/PROJECT_STATUS.md)
- [현행 기술 계약](../docs/final/2026-12-02/EVALUATION_CONTRACT.md)
- [로컬 실행·재현](../docs/final/2026-12-02/REPRODUCE.md)
- [기존 실제 채점 및 API 자료](../docs/backend/)
