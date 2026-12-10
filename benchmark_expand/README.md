[12/10 사진 대조 후 최신 검토 및 실행](RECHECK.md) · [100장 변경표](changes100.csv)

이전 초안과 분포는 아래 참고자료에 보존했습니다.

[이전 · 100장 통합 검토와 기본·대조 분리 평가](REPORT100.md)

[12월 10일 실제 구축 수량, AI 판정 분포 및 50장 통합 검토 절차](REPORT50.md)

# 생활도로 벤치마크 확장 · 12월 10일

## 무엇이 만들어지는가

AI Hub 71784의 K/V 전방 이미지와 원천 라벨을 사용한다. 400장, 30장, 추가 20장은 상한이다. 실제 수량과 촬영 그룹 수는 stats.json에서 확인한다. 하위 묶음은 원천 객체 묶음에 포함된다. 원천 정답, 팀이 작성한 공간 관계 정답, 예측 수를 더해 데이터 규모로 보고하지 않는다.

- SourceBenchmark.zip은 원천 객체 평가용 인덱스, 상대 경로, 이미지·라벨 해시, 원래 객체 ID, 세부 분류, 원본 segmentation, 표시 가능한 윤곽 조각, 정규화 xyxy 박스를 담는다. 원본 이미지는 AWS에 유지한다. 윤곽의 위상과 완전성은 자동 승인하지 않는다. 동일 숫자 ID에 복수 이름이 있으면 모두 보존한다. TruckBus와 Two-wheel Vehicle은 더 세분화하지 않는다.
- ReviewPack.zip은 내부 검토용 사진 포함 HTML, 구성표, 제외 사유와 데이터 카드다. 원천 이용 조건에 따라 내부에서만 사용한다. 압축을 풀고 브라우저로 연다.
- review30.html은 첫 30장, extra20.html은 다음 최대 20장이다. 두 묶음 모두 관계 상태 R1·R2·R3가 목표다. 근거 번호는 보조 메모다. D·영역 Polygon·대응·객체 전수 검수까지 완료됐다고 표시하지 않는다.
- source_check.html은 나머지에서 일정 간격으로 뽑은 최대 20장의 원천 표시 표본 점검용이다. 박스와 윤곽을 켜고 누락·오분류·중복·좌표 오류를 메모한다. 문제 항목은 인덱스 ID별로 따로 기록해 수정본 또는 제외 목록을 버전 관리한다. 표본 점검만으로 전체를 검수 완료로 표시하지 않는다.

## 선정과 한계

기존 저장소의 실제 Dev 12장 및 신규 진단 12장의 상위 촬영 시각 그룹과 같은 원본 해시를 제외한다. 신규끼리도 파일 해시 중복을 제거한다. 그룹별 사용 횟수가 가장 적은 후보부터 고르고 도로·시간·날씨·카메라·작은 보행자·중앙부 객체 희소성·주차 표식 다양성을 고려한다. 동점은 고정 시드 1210으로 결정한다. 중앙부 희소성은 R1 부재를 보장하지 않는다. 관계의 최종 분포는 검토 후 계산한다.

촬영 그룹이 부족하면 같은 그룹의 다른 이미지가 포함될 수 있다. 이미지 수와 그룹 수를 함께 보고한다. similarity_flags.csv가 있으면 인접 프레임이나 기존 장면과 유사한지 눈으로 대조한다. 16×16 차이 해시 거리 20 이하는 검토 후보일 뿐이다. 동일 노선, 별도로 사용한 개발 사진, 기존 학습 노출 여부를 추가로 확인한다. 다른 용도로 사용한 이력이 있는 경우 메모 후 제외한다. 독립성이 확인되기 전에는 신규 후보로 표시한다. 표본은 조건 다양성을 위한 목적 표집이며 한국 도로 분포를 대표하지 않는다.

## 검토와 승인

1. 팀 서버에서 저장소 루트로 이동해 bash benchmark_expand/start.sh 실행. GPU 불필요. /data/aihub_71784/final_1210/benchmark_build.log 마지막 READY 확인.
2. 두 검토자는 각자 원본 HTML에서 시작한다. 다른 답을 보지 않고 읽을 때는 별도 브라우저 프로필을 사용한다. 검토자 ID와 AI 보조 여부를 사실대로 기록한다. 보류·제외·원천 오류에는 사유를 남긴다. 미완성도 JSON 저장 가능하다. 재개 시 본인의 저장 파일을 불러온다.
3. 합의 전 두 파일을 원본 그대로 별도 보관한다. AI 초안과 사람 검토본을 비교하면 AI-assisted로 기록한다. 교수님의 사후 검수는 실제 검수 범위와 날짜를 남긴다. 사람 두 명의 독립 검수 실적으로 대체하지 않는다.
4. 아래 명령으로 일치도와 차이를 계산한다. resolve.html이 생성되면 차이와 보류 건을 사진에서 확인하고 최종 판정과 사유를 입력해 JSON으로 저장한다. 양쪽 모두 사용 처리한 장면에서만 상태별 일치도와 κ를 계산한다. 양쪽이 같은 상태만 답해 κ가 정의되지 않으면 null이다. AI 보조 시 사람 간 독립 일치도로 인용하지 않는다.

```bash
B=/data/aihub_71784/final_1210/benchmark_expansion
PY=/home/ubuntu/infer/.venv/bin/python
"$PY" -m benchmark_expand.review compare "$B" core "$B/first.json" "$B/second.json"
# D에 위 명령이 출력한 core_review_... 경로 지정. 실제 승인자가 확인한 후 실행.
"$PY" -m benchmark_expand.review seal "$D" "실제 승인자" AI-assisted --resolution "$B/resolution.json"
# 조정 대상이 0개인 경우 --resolution과 뒤 파일 경로 생략. 공동 검토는 joint, 사람 독립 검토는 independent-human.
# 추가 묶음은 core 대신 extension으로 따로 진행한다.
```

## 평가 및 인계

평가 전에 포함 목록·정답·코드·모델·프롬프트를 확정하고 sealed/lock.json과 Git 커밋을 보관한다. 기존 개선 실험과 GPU 중복 실행을 피한다. 새 자료에서 성적을 보고 다시 조건을 선택하면 해당 결과는 개발 진단으로 구분한다.

```bash
bash benchmark_expand/run_sealed.sh "$D/sealed"
```

두 모델에 간소화 및 확대를 동일하게 적용한다. 모델 입력에는 원본 사진과 고정 지시문만 들어간다. scores.json은 관계 분포, 항상 P 기준선, 규격 통과, 관계별 정답, 혼동 내역, 촬영 그룹 균등 평균을 제공한다. details.csv와 Evaluation.zip은 내부 인계용이다. 기존 플랫폼의 전체 명세 공식 점수와 구분한다. 조건별 30건 미만은 탐색으로 표기한다.

원천 객체 평가는 별도다. 객체 전체를 예측한 JSONL을 준비한다. 각 줄은 item_id와 objects 배열을 가지며 객체는 category와 box를 가진다. 분류는 source 파일의 category, 좌표는 정규화 xyxy를 사용한다. 진행 영역 안 객체만 답한 R1 출력을 전체 객체 채점에 그대로 넣지 않는다. 같은 분류와 Box IoU 0.5 이상으로 일대일 대응한다. 누락 요청은 빈 예측으로 처리하며 crowd 포함 장면은 제외한다. 원천 라벨 대비 일치 결과로 명시한다.

```bash
export PYTHONPATH="$(cat /data/aihub_71784/final_1210/extra_packages_path.txt)"
"$PY" -m benchmark_expand.source_score "$B" predictions.jsonl
```

## 마지막에 한 번만 검토하는 경우

이번 일정의 기본 경로다. 독립된 두 검토 파일이 없다면 위 compare 절차를 사용하지 않는다. ReviewPack.zip의 사진과 원천 표시를 검토해 AI_draft를 작성하고 아래 명령으로 최종 검토 HTML에 넣는다. 모델 비교 결과를 보지 않고 진행한다. 초안은 모든 장면이 작성 중으로 시작하며 검토자가 사용·보류·제외를 선택한다. 승인 전에는 검토 완료 수에 포함하지 않는다.

```bash
"$PY" -m benchmark_expand.finalize prepare "$B" core "$B/core_draft.json"
# core_final.html 검토 후 내려받은 JSON을 서버에 전달
"$PY" -m benchmark_expand.finalize seal "$B" core "$B/core_draft.json" --review "$B/core_review.json"
```

출력된 sealed 폴더로 평가를 실행한다. 추가 묶음도 같은 방법으로 분리 처리한다. 결과는 AI 보조와 최종 사람 검수로 기록하며 독립 검토자 일치도는 미산출이다.
