# 12월 10일 추가 검토와 실행 순서

## 현재 구분

- 기존 12장은 관계 진단용이다. 입력 목록은 AWS /data/aihub_71784/final_1210/diagnostic_input.json, 원본 루트는 /data/aihub_71784/images 이다. 이미 실행한 비교를 반복하지 않는다. 정식 Test 동결 여부는 별도 확인한다.
- 기존 99장은 승인된 개발 자료다. 두 모델과 두 입력 조건의 396회 결과를 보존한다. 신규 사진은 같은 원천 400장 안의 별도 녹화 120건이다. 전체 원천에서 무작위 추출한 외부 검증은 아니다. 신규 결과는 검토가 끝날 때까지 열지 않는다.
- 사진 초안은 104장 포함 후보와 진행축 보류 16장이다. AI 보조 후 사람의 일괄 검토는 독립적인 두 사람의 합의와 구분한다. R1~R3 관계만 채점한다. 현재 R2 부재 사례가 없어 부재 탐지 성능은 산출할 수 없다. 모두 있음 기준은 235/312다. 최종 승인 후 다시 계산한다. 추론 실패 포함 점수, 형식 통과율, 관계별 혼동행렬과 지원 표본 수, 재시도 전후를 함께 보고한다.
- 영상 28건 중 변환 오류 1건, 검토 가능한 27건 중 외부 고정 시점 제외 3건, 보류 19건, 다른 도로의 접촉 후보 5건이다. 후보 12시점 중 단일 후보 11건, 복수 후보 1건이다. 정확한 최초 접촉이 불명확하면 보류한다. 채택된 경우에도 생활도로 결과와 분리한다. 위치는 IoU 및 IoU 0.5 통과율, 선택은 복수 후보만 별도 표시한다. 영상 수와 시점 수를 병기하고 같은 영상의 반복 시점은 독립 표본으로 계산하지 않는다. 새 복수 후보만으로 순위를 주장하지 않는다.
- 현재 수치는 검토 전 구성이다. 영상 02의 손상된 전환본은 제외 기록에 남긴다. 원본 영상과 사진, 검토 파일 및 정답은 팀 내부에서 관리한다.

## AWS 실행

이미 시작한 dev와 newphotos는 반복 실행하지 않는다. 로그 끝의 COMPLETE_dev 및 COMPLETE_newphotos를 확인한다. START 후 대기는 공용 잠금일 수 있다. 아래 절차는 사람이 검토 후 저장한 파일을 각각 incoming_photo.json, incoming_video.json으로 AWS validation_v2 폴더에 둔 경우에만 사용한다. 검사가 승인 실체나 관찰 정확성까지 보장하지는 않는다. 기존 validation.sh 단독 실행은 새 승인 검사를 자동 호출하지 않으므로 아래 순서를 지킨다.

```bash
cd /tmp/team1-validation-YP5Uzp/repo
D=/data/aihub_71784/final_1210/validation_v2
git fetch origin release/final-20261210 &&
git show FETCH_HEAD:benchmark_expand/check_batch1210.py > "$D/check_batch1210.py"
tail -n 5 "$D/dev.log" "$D/newphotos.log"
```

사진은 COMPLETE_newphotos 후 실행한다.

```bash
grep -q '^COMPLETE_newphotos ' "$D/newphotos.log" &&
python3 "$D/check_batch1210.py" photo "$D/incoming_photo.json" --install &&
bash benchmark_expand/validation.sh scorephotos
```

영상은 채택된 시점이 있을 때만 실행한다. GPU를 사용한다.

```bash
python3 "$D/check_batch1210.py" video "$D/incoming_video.json" --install &&
bash benchmark_expand/validation.sh newvideos
```

각 로그의 COMPLETE 표기와 dev_results.zip, scorephotos_results.zip, newvideos_results.zip을 확인한다. 먼저 저장된 승인본과 다르면 덮어쓰지 않는다. git 작업 디렉터리가 바뀌었으면 기존 실험과 같은 코드 버전 5304c86을 사용한다.
