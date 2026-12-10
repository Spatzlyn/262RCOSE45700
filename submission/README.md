# 실행 및 인수 안내

저장소 루트에서 진행합니다. 공개 코드로 추가 검증 집계와 API를 조회할 수 있습니다. 제출용 영상은 실제 운영 화면을 녹화한 자료입니다. 공개 저장소의 예전 샘플 Store에는 운영 중인 모든 Run과 원본 영상이 들어 있지 않습니다.

## 1. CPU 환경과 자동 검사

Python 3.12를 권장합니다. Linux 기준 명령입니다.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt -r docs/final/2026-12-02/requirements-qa.txt
python -m pytest -q backend/tests ai_model/track2/test_run_track2_v2.py ai_model/inference/tests/test_package.py benchmark_expand
python submission/check_release.py
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8890
```

통합 환경에서 위 테스트 범위 94개 통과. 의존성 경고가 있었고 새 가상환경의 고정 버전 설치 전체는 별도 검증하지 않았습니다. 로컬 API와 Chromium에서 아래 집계 조회를 확인했습니다. 운영 서버 재배포는 수행하지 않았습니다.

## 2. 가장 빠른 시연

1. 브라우저에서 [개별 평가 화면](../frontend/f3-f5/instances.html)을 로컬 파일로 열고 API 주소에 http://127.0.0.1:8890 입력 후 연결합니다.
2. 추가 검증 실험을 선택합니다. 사진 104장·312문항의 6조건과 영상 5건·12시점이 표시됩니다. 문제 발생 시 http://127.0.0.1:8890/api/experiments/final_1210_validation 응답을 먼저 확인합니다.
3. 승인된 운영 환경에서는 12장 개별 평가에서 kakao_diag_a와 kakao_diag_b를 비교합니다. 공식 비교 제한과 N/A 사유를 확인합니다. 장면 목록에서 같은 정답을 클릭해 누락과 예측 위치를 대조합니다.
4. F1~F5 · T2로 돌아가 같은 서버 주소를 지정하고 Track 2의 expansion20을 선택합니다. 시점을 바꿔 후보 선택 성공과 직접 위치 실패를 대조합니다. 미디어 권한이 없으면 제출 ZIP의 demo/Team1.mp4를 재생합니다.
5. 녹화의 대략적인 순서는 0초 비교 요약, 12초 관계별 오류, 24초 장면 대조, 36초 추가 검증, 52초 기존 영상 리포트, 64초 판단 시점 재생입니다. 녹화 후 추가한 개발 진단 436회는 문서에만 수록했습니다.

## 3. 검토 및 재현

- [상세 라벨 인계](../docs/final/2026-12-10/box12/AGREED.md)에서 ID와 해시를 대조합니다. 복호화 키는 승인된 팀 경로로만 전달합니다. 원천 PNG, 영상, 모델 가중치, 운영 Store 및 비공개 검토본을 공개 저장소에 올리지 않습니다.
- [사진 선정표](../benchmark_expand/validation/selection120.csv), [영상별 기록](../benchmark_expand/validation/video_rows.csv), [사진 구간](../benchmark_expand/validation/photo_ci.csv), [영상 구간](../benchmark_expand/validation/video_ci.csv)을 참고합니다. 원본 검토본은 덮어쓰지 않습니다.
- 승인 환경에서 newphotos_results.zip, scorephotos_results.zip, newvideos_results.zip을 한 폴더에 둡니다. 아래 첫 인수를 그 폴더로 변경합니다. 원본 응답과 검토 파일이 필요하며 GPU는 사용하지 않습니다.

```bash
python -m benchmark_expand.validation.audit_final /path/to/results > /tmp/team1_recomputed.json
python - <<'PY'
import json
from pathlib import Path
load=lambda p: json.loads(Path(p).read_text())
assert load('/tmp/team1_recomputed.json') == load('benchmark_expand/validation/final_metrics.json')
print('metrics match')
PY
```

- [개발 입력 변경 실험](../benchmark_expand/diagnosis/README.md)과 [검증 실행기](../benchmark_expand/validation.sh)는 팀 AWS 경로를 전제로 합니다. 새 환경에서는 체크포인트 경로, 원천 데이터 위치, 검토 파일과 출력 디렉터리를 먼저 맞춥니다. 저장 응답 재검산과 GPU 재추론을 구분합니다.
- 문서 재생성은 이 폴더에서 Noto Serif/Sans CJK KR 설치 후 각 tex 파일을 XeLaTeX로 컴파일합니다. style.tex를 같은 폴더에 둡니다.

## 4. 통합 범위

기준 cfa42bf. 데이터 293d387, 모델 179a375는 이미 포함되어 있었고 백엔드 f627473과 프론트 c9a9cf0을 통합했습니다. 화면 문구는 수정 첫 응답과 재시도를 구분하고 동일 좌표의 원인을 단정하지 않도록 조정했습니다. 운영 화면 재촬영은 하지 않았습니다. 최종 문서는 과거 브랜치의 대기 문구보다 우선합니다.
