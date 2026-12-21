# AWS 종료 전 프로젝트 백업

이 백업은 팀 프로젝트 자료를 개인 PC로 옮기기 위한 것입니다. 압축은 암호화되지 않습니다. 운영 기록, 비공개 라벨, 학생 정보, 도로 영상이 포함될 수 있으므로 접근 제한 저장소에 보관하세요. 파일명으로 키와 환경 파일을 제외하지만 모든 로그 내용을 검사하지는 않습니다. 공개 Drive나 GitHub에 올리지 마세요.

## 보존 범위

- 01_core.zip — 운영 backend-store, 검토본, 주요 결과 ZIP, 추가 진단, 이용 가능한 패키지 버전. 캐시 등 제외.
- 02_sources.zip — 운영 목록·상세 12장·개발 99장·추가 후보 120장에서 찾은 원본 사진과 해당 라벨, AI Hub 597의 서버 Validation 폴더.
- 03_experiments.zip — final_1210 작업 폴더의 나머지 검토·실험 기록. 앞 파일과 일부 중복. 최신 시각화 추출물은 별도 Team1_AWS.zip으로 내려받으세요.
- STATUS.txt에서 각 READY 파일과 누락·변경을 확인하세요. EXCLUSIONS.txt는 제외 경로입니다. 운영 데이터 쓰기를 잠시 피하고 복사 중 변경되면 다시 백업하세요.
- 전체 EC2 이미지, 미사용 생활도로 원본 전체, 모델 가중치, 설치 환경 자체, 비밀 키, 다른 경로의 미커밋 작업은 보장하지 않습니다. 서버 및 계정이 종료되기 전에 PC로 내려받고 해시와 실제 파일을 확인하세요.

## 복구 순서

1. 동일 제출 코드의 복사본을 준비합니다. 압축 파일의 SHA256을 비교합니다. Linux에서 새 빈 디렉터리에 03, 02, 01 순서로 풉니다. 중복 파일은 마지막에 01을 우선합니다. INVENTORY.txt는 각 압축별 목록입니다.
2. 원본 백업은 그대로 보관하고 작업용 사본에서 실행합니다. 저장소 루트에서 submission/README.md의 Python 의존성을 설치합니다.
3. 아래 DATA를 실제 복원 디렉터리로 바꿉니다. 저장소의 기본 Store 대신 복구한 Store를 지정합니다.

```bash
DATA=/absolute/path/to/restored
export BACKEND_STORE="$DATA/backend-store"
export IMAGE_ROOT="$DATA/aihub_71784/images"
export VIDEO_ROOT="$DATA/aihub_597/2.Validation"
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8890
```

4. /api/experiments/final_1210_validation, /api/instances/runs/kakao_diag_a, /api/track2/runs/expansion20/report를 조회합니다. frontend/f3-f5/instances.html에서 로컬 주소로 연결합니다. 사진과 영상 재생까지 확인합니다. 운영 절대경로가 저장된 경우 복원 위치에 맞게 경로를 조정합니다.
5. GPU 재추론은 별도 모델 접근과 가중치가 필요합니다. 인증값은 새로 발급합니다. API 조회용 복구와 운영 환경 전체 복구를 구분하세요.
