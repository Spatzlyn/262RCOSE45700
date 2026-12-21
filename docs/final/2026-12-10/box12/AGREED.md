# 신규 Test 12장 · 개별 객체와 Polygon 합의 GT

2026-12-10 윤유경·한태문이 AI 보조 v5 수정안에 합의했다. 이전 Draft 안내보다 이 문서가 우선한다. 두 사람이 각각 윤곽을 독립 작성한 이력이나 일치도는 산출하지 않았다. 99장 개발 실험, 신규 120장, Track 2와 구분한다.

[암호화된 실제 GT 묶음](gt.enc) · 버전 `polygon12-v5-consensus-20261210` · 암호는 팀 내부에서 별도 전달. 원본 사진과 복호화한 파일은 공개 저장소에 올리지 않는다.

## 혜승님 · AWS에서 풀기

아래 블록을 AWS 터미널에 붙여 넣고 암호를 입력한다. 현재 브랜치, GPU 작업, 운영 저장소는 변경되지 않는다. 마지막 줄의 경로를 복사한다.

```bash
(
set -euo pipefail
umask 077
cd /home/ubuntu/team1-model-1210
git fetch origin release/final-20261210
D=$(mktemp -d /data/aihub_71784/final_1210/polygon12-reviewed.XXXXXX)
git show FETCH_HEAD:docs/final/2026-12-10/box12/gt.enc > "$D/gt.enc"
cd "$D"
echo '0ff6f562c4e17dad6338a2b20c329a355cbae3a1230a1186503195054a403198  gt.enc' | sha256sum -c -
openssl enc -d -aes-256-cbc -pbkdf2 -iter 300000 -in gt.enc -out gt.zip
echo '83b7b42543f662e9a9ceca3b2833ef20cf0b1d455306e46c244f42757ed78067  gt.zip' | sha256sum -c -
python3 -m zipfile -e gt.zip .
sha256sum -c SHA256SUMS
pwd
)
```

실제 API와 같은 환경 및 BACKEND_STORE를 사용하는 백엔드 저장소 루트에서 아래 블록을 실행한다. 경로를 물으면 위 마지막 줄을 붙여 넣는다.

```bash
read -r -p 'GT directory: ' D
python -m backend.tools.import_references references "$D/references_reviewed.jsonl" --dry-run
```

12건 모두 통과하면 기존 저장소 백업 및 기존 버전 보존을 확인한 뒤 같은 환경에서 아래 명령으로 등록한다. ID 또는 이미지 해시 불일치가 있으면 먼저 서버 카탈로그를 확인한다. 기존 고정 결과는 덮어쓰지 않는다.

```bash
python -m backend.tools.import_references references "$D/references_reviewed.jsonl"
```

등록 후 버전, 실제 채점 분모, 제외 사유를 PM에게 공유한다. API 응답에는 검토 상태와 제외 사유를 표시하고 정답 파일은 모델 입력에 포함하지 않는다.

## 평가 범위

- references_reviewed.jsonl 12행이 등록 파일이다. 기존 R1·R2·R3 상태 36개를 유지했다. 전체 객체 속성, 대응 행동 등은 추가 승인하지 않았다.
- geometry.jsonl에 점유 53개, 연결부 17개, 가림 근거 12개가 있다. boxes.csv는 모든 조각을 감싸는 외접 상자다. 82는 표시 근거 수이며 실제 위치 채점 분모와 다르다.
- scope.jsonl에 장면별 제외 항목을 기록했다. 02 R2는 불확실(U)이므로 위치 제외. 04·10·11은 주의 대상의 접지가 미확정이다. 현 채점기가 해당 예측을 오탐으로 셀 수 있어 세 사진의 R1 위치만 보수적으로 보류했다. 이는 PM 합의 내용을 보존하기 위한 채점 설정이다. R1 9개, R2 11개, R3 12개로 총 32개 장면·관계 조합이 위치 평가 대상이다.
- 기존 final_track1.snapshot은 확정 상태인 모든 관계의 전수 위치 검토를 요구한다. 현재 세 항목 보류로 전체 freeze는 불가하다. 부분 평가로 명시하고 미산출은 사유와 함께 N/A로 표시한다. 전체 고정이 필요하면 세 항목 판정 또는 모호 대상 제외 규칙과 독립 검토 기록 요건을 별도로 해결한다.
- 기준 커밋 92082651에서 원래 검토본의 ID·사진 해시로 임시 카탈로그를 구성했다. check_reference, 채점기 항목 포함·제외 검사 및 import_references --dry-run 12건 통과. 실제 운영 등록·재채점은 미확인이다.

## 연오님 · 표시

item_id와 id로 geometry.jsonl을 연결한다. parts의 모든 조각을 각각 닫아 그린다. 좌상단 기준 정규화 좌표에 실제 표시 이미지 폭과 높이를 곱하고 여백을 더한다. 02 O8의 네 조각, 03 C1의 두 조각은 각각 하나의 근거다. 호환용 단일 경로는 일부 조각만 담으므로 이 두 건은 단일 Polygon 검수 플래그를 껐다. 외접 Box IoU와 Polygon 일치도는 따로 표시한다.

attention.jsonl의 H 5개는 주황색과 note로 표시한다. 양성·음성 점유 정답에 넣지 않는다. 04 주차면 차량, 10 화면 오른쪽 보행자 두 명, 11 황색선 접촉 및 발이 가려진 두 사람이다. [검토 화면](OPEN_REVIEW.md)과 [수정 이력](REVIEW5.md)은 시각 대조용이다.
