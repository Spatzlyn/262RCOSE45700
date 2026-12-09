# 12/06 공동 작업본 검증

> [12/09 통합 결과와 남은 인계 순서](STATUS_1209.md)를 먼저 확인하세요. 신규 12장 1차 검토, 두 모델 개발 실험, 영상 재추론 및 비교 화면 통합까지 진행했습니다. 아래 일정과 실험 대기 표시는 이전 기록입니다.

## 완료

- 기존 12/03 데이터 승격(9장)에 맞춘 두 테스트의 기대값 수정. 기존 6장 Run/GT 원문 수정 없음.
- CPU 자동 테스트 60 passed, 1 skipped: backend/tests 및 ai_model/inference/tests/test_package.py. 현재 환경에 Shapely 미설치로 기존 topology 테스트 제외.
- 신규 instance 테스트: 복수 관계 일대일 매칭, 가까운 객체 누락 차등, 중복 FP, 형식 실패 FN, 미검수 N/A, 간단한 Polygon 위상 검사, scoped freeze + manifest + 두 first-response Run 등록·비교, reference 변경 거부. 모두 synthetic fixtures이며 모델 성능 결과 아님.
- 기존 실제 Dev 3장(pilot_002, pilot_003, pilot_005) 원본 이미지 hash 3/3 대조 및 private 검수 HTML 생성 확인. 새 GT 및 GPU inference 수행하지 않음.
- 작은 synthetic 15-frame/15fps 영상으로 Track 2 private 검수 폴더, 결정 프레임의 원본 크기와 1쌍의 번호 표시 이미지 생성 확인. 팀 AWS 4개 사고 영상에서의 검증은 아직 필요.
- 3개 신규 HTML의 JavaScript syntax check 통과. 실제 브라우저 UI 동작 및 실제 video seek는 팀 브라우저/서버에서 검증 필요.

## 남은 실제 실행

- AWS 신규 10~12장 선정, 독립 두 사람 검수 및 합의, core scope Test freeze.
- 두 개 실제 checkpoint Dev smoke 이후 동일 Test 추론(새 runner GPU 호환 및 실제 결과 미확인).
- Track 2 4개 영상의 review와 v2 runner(PyAV), 28개 입력 및 최초 응답, 실제 미디어 재생.
- 실제 저장 Run의 API 및 두 모델 결과를 사용한 UI 통합, 최종 배포 및 시연.

실제 독립 평가·추론·검수 수치는 아직 0건. 기술 준비가 끝났다는 사실을 성능 실험이나 제출 완료로 해석하지 않는다.
