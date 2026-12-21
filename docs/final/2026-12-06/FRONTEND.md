# 고연오님 · 프론트엔드 마무리

> [12/09 통합 결과와 남은 인계 순서](STATUS_1209.md)를 먼저 확인하세요. 신규 12장 1차 검토, 두 모델 개발 실험, 영상 재추론 및 비교 화면 통합까지 진행했습니다. 아래 일정과 실험 대기 표시는 이전 기록입니다.

목표: 동일 Test 모델 비교 및 개별 관계 오류 상세 분석, Track 2 실제 영상/판단 시점 연동, 최종 시연. 신규 비교/오류 화면 코드는 작성되어 있고 기존 F1~F5 및 Track 2를 유지. 12/7까지 기존 API에서 N/A·화면 동작 점검, 12/9 실제 결과 연결, 12/10 12시까지 시연 검증.

## 0. 시작 위치

- [공동 시작 브랜치](https://github.com/Spatzlyn/262RCOSE45700/tree/release/final-20261210)
- [신규 모델 비교 및 오류 화면](https://github.com/Spatzlyn/262RCOSE45700/blob/release/final-20261210/frontend/f3-f5/instances.html)
- [기존 F1~F5 + Track 2](https://github.com/Spatzlyn/262RCOSE45700/blob/release/final-20261210/frontend/f3-f5/app.html)
- [개별 관계 API 코드](https://github.com/Spatzlyn/262RCOSE45700/blob/release/final-20261210/backend/app/instance_api.py)

로컬 PC의 PowerShell 또는 터미널:

```bash
git clone --single-branch --branch release/final-20261210 https://github.com/Spatzlyn/262RCOSE45700.git team1-frontend-1210
cd team1-frontend-1210
git switch -c work/frontend-final-1210
python -m http.server 8000 --bind 127.0.0.1 --directory frontend/f3-f5
```

Windows에 python 대신 py가 있다면 py -m http.server ... 사용. 브라우저 주소 http://127.0.0.1:8000/app.html 및 http://127.0.0.1:8000/instances.html 열기. app.html 상단 ‘개별 관계 평가 ↗’에서 신규 화면 이동.

## 1. 실제 API 연결 전 화면 인수

- [ ] 혜승님이 AWS의 localhost:8890 staging API를 준비하면 SSH 포트 포워딩 실행. 아래 명령의 PEM 경로/호스트는 본인이 기존에 접속하던 팀 승인 SSH 정보 사용. 키 또는 API secret을 Git에 올리지 않기.

```bash
ssh -N -L 8890:127.0.0.1:8890 -i "기존 PEM 파일 경로" ubuntu@기존_팀_AWS_호스트
```

터널 터미널 실행 지속. 로컬에서 http://127.0.0.1:8890/api/health 접속 성공 확인. 이미 혜승님이 접근 가능한 팀 API 주소를 제공했다면 해당 주소 사용. 운영 API를 이전 주소로 추측하거나 공개적으로 개방할 필요 없음.

- [ ] instances.html의 API 주소를 http://127.0.0.1:8890로 변경 → 연결. 과거 v11_a_rev6_pilot6 등은 instance 승인/새 Run 계약이 없어 N/A 및 사유가 보여야 정상. 가짜 데이터의 수치를 actual Run처럼 표현하지 않기.
- [ ] UI의 한글, 좁은 화면, 버튼 및 표 스크롤 확인. API 실패 시 실패 표시. 실제 결과가 없으면 비워둘 것.
- [ ] 현재 구현 기능: 두 Run 선택, 종합 점수/상태 정확도/Strict Pass, R1~R3 TP/FN/FP 및 분모, 유형·근접도·크기별 recall, 장면 시각화. 부족한 표시/버그가 있으면 instances.html에서 수정.

## 2. 실제 모델 결과 연결 (12/9)

혜승님으로부터 final_t1_model_a, final_t1_model_b Run ID와 SSHTunnel/API 주소 전달받기. 최종 ID가 변경되면 전달받은 실제 ID 사용.

- [ ] instances.html에서 Run A와 Run B 각각 선택 → 비교.
- [ ] 서버 응답의 comparable=true 여부 및 동일한 독립 Test 분모 확인. false일 때는 reason을 보여주고 공식 점수 차이를 표시하지 않음.
- [ ] 종합 점수 및 관계 상태 정확도·가중 F2가 실제 응답과 같게 표시되는지 확인. 상태 점수와 개별 검출 점수 구분.
- [ ] 모델별 R1/R2/R3 정답 개수, 검출, 누락, 오검출, Recall, F2 확인. 정답 개수 0인 지표 N/A.
- [ ] 유형별/근접도별/크기별 검수 GT 개수와 검출·누락·recall 확인. R3는 가림을 만들었다고 확인된 객체 유형, 불명확은 unknown.

실제 API 확인용:

```text
/api/instances/runs
/api/instances/runs/final_t1_model_a
/api/instances/compare?base=final_t1_model_a&target=final_t1_model_b
```

응답의 base/target.summary.relations, by_category/by_proximity/by_size, items[].relations[R1/R2/R3].instances 사용. 0점/미계산(null)/미검수 구분.

## 3. 개별 오류 화면

- [ ] 실제 여러 관계가 있는 장면 선택. 이미지가 로딩되고 D 파란색 표시 확인.
- [ ] 동일 사진에 초록색 TP, 빨간색 FN, 주황색 FP geometry 표시. 검수 Polygon이면 실선, 모델/Box는 점선. Polygon IoU가 아닌 Box IoU 채점임을 명시.
- [ ] 한 개 정답에 대한 두 예측이 한 번만 TP로 표시. 실제 관계가 3개 중 2개 검출이면 TP=2, FN=1, Strict Fail 표시.
- [ ] 관계·정답/예측 ID·IoU·객체 유형·근접도·가중치 확인. 객체를 선택하기 쉬운 개선이 필요하면 클릭 하이라이트 추가.
- [ ] 서로 다른 모델의 동일 장면에서 누락·오검출 차이가 보이도록 화면 확인. 미검수 geometry의 Polygon을 정답처럼 표시하지 않기.
- [ ] 사진 실패 시 ‘불러오지 못함’ 문구가 나오는지 확인하고 혜승님에게 해당 item_id 전달.

## 4. Track 2 실제 영상 연동

- [ ] 기존 app.html에서 API 연결 → Track 2 진입 → final_t2_v2 Run 선택. 기존 draft 28건과 새 Run 구분.
- [ ] 혜승님에게 4개 H.264 영상 및 결정 시점 frame 28쌍 준비 완료 여부 받기.
- [ ] 실제 영상 재생/정지/seek 및 판단 시점 선택. 선택 시 해당 결정 프레임과 후보 번호, 모델 선택, 정답 대상, direct box, 평가 제외 사유 확인.
- [ ] 최초 충돌 이전 평가 대상과 제외(충돌 후, 2초 초과, 미검수, 대상 불확실)가 구분되어야 함. 28개 요청 전체가 점수 분모라고 표현 금지.
- [ ] 영상 응답 Range 206 및 video currentTime 변동 확인. 브라우저 개발자 도구 Network에서 비디오/프레임 오류 체크. 원본 MPEG4 재생 실패면 H.264 복제본 요청.
- [ ] candidate-assisted 위치와 직접 좌표 출력 구분. 사고 영상 4개 Dev 진단, 미래 좌표 예측으로 표현하지 않기.

## 5. 최종 시연 및 산출물 (12/10 오전)

- [ ] 1: 실제 모델 선택 → 2: 종합 점수 및 관계별 통계 비교 → 3: 다중 관계 누락 장면 → 4: 보행자/차량 취약 유형 → 5: Track 2 실제 영상/시점 이동 순서로 실제 화면 녹화(1~2분). 원천 데이터 공개 가능 범위 확인.
- [ ] 12/10 12시까지 실제 API 응답과 화면 캡처 4~6장 및 시연 파일/접근 가능한 팀 내부 경로를 유경님에게 전달. 네트워크 장애 대비 로컬 재생 파일 준비.
- [ ] docs/final/2026-12-06/frontend_result.md에 URL(비밀 제외), Run ID, 확인한 장면, 영상·seek 성공 여부, 오류/미확인 사항 기록.

```bash
git status --short
git add frontend/f3-f5/app.html frontend/f3-f5/instances.html docs/final/2026-12-06/frontend_result.md
git diff --cached --stat
git commit -m "Finalize instance visualization and live demo"
git push -u origin work/frontend-final-1210
```

완료 기준: 실제 두 Run 비교와 점수 확인, 검출·누락·오검출 오버레이, 종류별 통계, N/A 사유, 실제 Track 2 영상+시점 및 시연 자료. 기존 API나 화면을 불필요하게 다시 만들지 않아도 됨.
