# 하경흠님 · AI/모델 마무리

> [12/09 통합 결과와 남은 인계 순서](STATUS_1209.md)를 먼저 확인하세요. 신규 12장 1차 검토, 두 모델 개발 실험, 영상 재추론 및 비교 화면 통합까지 진행했습니다. 아래 일정과 실험 대기 표시는 이전 기록입니다.

목표: 서로 다른 사전학습 VLM 2종을 동일 독립 Test에서 비교, Track 2 v2 재추론. QLoRA 추가 학습은 멘토 의견대로 후순위. 12/7까지 Dev smoke, 12/9 수요일 12~18시 실제 결과 인계. CPU runner 준비 및 입력 검증 가능, CUDA 실실행 필요.

## 0. 시작 위치

- [공동 시작 브랜치](https://github.com/Spatzlyn/262RCOSE45700/tree/release/final-20261210)
- [새 Track 1 runner](https://github.com/Spatzlyn/262RCOSE45700/blob/release/final-20261210/ai_model/track1/run_final_comparison.py)
- [Track 2 v2 runner](https://github.com/Spatzlyn/262RCOSE45700/blob/release/final-20261210/ai_model/track2/run_track2_v2.py)
- [평가 계약](https://github.com/Spatzlyn/262RCOSE45700/blob/release/final-20261210/docs/final/2026-12-06/INSTANCE_CONTRACT.md)

기존 AWS GPU SSH 접속. 새 경로에 복제하고 tmux 별도 세션에서 진행. 기존 worker의 GPU 사용 여부를 혜승님과 확인.

```bash
git clone --single-branch --branch release/final-20261210 https://github.com/Spatzlyn/262RCOSE45700.git ~/team1-model-1210
cd ~/team1-model-1210
git switch -c work/model-final-1210
export FINAL=/data/aihub_71784/final_1210
export IMAGE_ROOT=/data/aihub_71784/images
export VIDEO_ROOT=/data/aihub_597/2.Validation
mkdir -p "$FINAL/model"
PY=~/infer/.venv/bin/python
test -x "$PY"
nvidia-smi
"$PY" -c 'import torch,transformers; print(torch.__version__,transformers.__version__,torch.cuda.is_available())'
```

GPU venv 위치가 다르면 실제 inference 환경의 Python 경로로 PY 수정. tmux 재접속 시 위 변수를 다시 설정. 기존 환경을 무작정 교체하지 않기.

## 1. 모델 2종 준비 및 Dev 시험 (12/7)

- [ ] Model A: 기존 Gemma 4 E4B IT snapshot 및 고정 revision 확인.

```bash
A_DIR=/data/models/gemma-4-E4B-it
A_ID=google/gemma-4-E4B-it
A_REV=4ecc2ba63bcac23ba4a767fc87025b1450f84c9c
ls "$A_DIR/config.json"
"$PY" -m ai_model.inference.verify_model --model-dir "$A_DIR" \
  --workspace "$FINAL/model/verify_a"
```

실제 경로 다르면 A_DIR 변경. 이미 해당 검증 보고서가 존재하면 원본 비교 확인. 불일치 시 PM에게 보고.

- [ ] Model B: 예전 세대 VLM 후보 Gemma 3 4B IT(실제 호환/접근 가능한 경우). 이미 로컬 checkpoint가 있으면 해당 경로와 실제 revision 사용. 없다면 권한 및 디스크 확인 후 팀에서 승인된 HF 접근으로 다운로드.

```bash
df -h /data
B_ID=google/gemma-3-4b-it
B_DIR=$("$PY" -c 'from huggingface_hub import snapshot_download; print(snapshot_download("google/gemma-3-4b-it"))')
B_REV=$(basename "$B_DIR")
ls "$B_DIR/config.json"
printf '%s\n' "$B_REV"
```

접근 거절, 다운로드 실패, GPU 호환 실패 시 PM과 사용 가능한 다른 VLM 1종 선택. 토큰 공개 금지. 동일 모델 프롬프트 A/B는 서로 다른 모델 비교가 아님. 두 모델 동일 입력·prompt·schema·seed·greedy·token/time·양자화 조건 유지. 모델별 고유 template 및 이미지 처리 차이는 실행 기록에 명시.

- [ ] 기존 Dev 3장 입력 전용 manifest 생성 및 이미지 hash 확인.

```bash
"$PY" -m backend.tools.final_track1 manifest \
  --split-version v11-pilot-dev-20261203 --scope dev \
  --item-id pilot_002 --item-id pilot_003 --item-id pilot_005 \
  --out "$FINAL/model/dev_manifest.json"
"$PY" -m ai_model.track1.run_final_comparison \
  --manifest "$FINAL/model/dev_manifest.json" --images-root "$IMAGE_ROOT" --check-only
```

check-only n_images 3, gpu_executed false 확인. GPU 추론 결과가 아님.

```bash
"$PY" -m ai_model.track1.run_final_comparison \
  --manifest "$FINAL/model/dev_manifest.json" --images-root "$IMAGE_ROOT" \
  --model-dir "$A_DIR" --model-id "$A_ID" --revision "$A_REV" \
  --run-id final_dev_a --out "$FINAL/model/dev_a"
"$PY" -m ai_model.track1.run_final_comparison \
  --manifest "$FINAL/model/dev_manifest.json" --images-root "$IMAGE_ROOT" \
  --model-dir "$B_DIR" --model-id "$B_ID" --revision "$B_REV" \
  --run-id final_dev_b --out "$FINAL/model/dev_b"
```

- [ ] 각 out/predictions/의 3개 파일, raw_text/output_text, attempt=1, status, 입력 hash 확인. 출력 schema와 R1/R2/R3의 복수 ID를 혜승님과 확인. R3: 관찰 가능한 가림 단서, 숨은 공간의 윤곽 추측 금지.
- [ ] Dev에서만 모델 로딩·프롬프트·출력 형식 오류 수정. 수정 시 양쪽 모델 동일한 prompt/설정으로 새 Dev Run ID에 실행. 기존 결과 덮어쓰지 않기.
- [ ] GPU 1종씩 순차 실행. Dev 3장 실행 시간으로 Test 소요 시간 추산 및 공유.

## 2. Track 2 실제 재추론 (GT 대기 중 병행)

- [ ] 원본 경로가 다르면 기존 영상 루트에 맞게 수정. 후보 입력 manifest만 사용. 사고 시점/정답 ID는 입력 금지.

```bash
ls -ld "$VIDEO_ROOT"
"$PY" -c 'import av; print(av.__version__)'
"$PY" -m ai_model.track2.run_track2_v2 \
  --candidates-json docs/backend/track2/candidates_for_model.json \
  --video-root "$VIDEO_ROOT" --out "$FINAL/model/t2_check" --check-only
```

- [ ] "$FINAL/model/t2_check/input_summary.json"에서 28건 input_verified 확인. input_error가 있으면 실제 원본과 후보 맵 대조. 모두 확인 후 실제 추론.

```bash
"$PY" -m ai_model.track2.run_track2_v2 \
  --candidates-json docs/backend/track2/candidates_for_model.json \
  --video-root "$VIDEO_ROOT" --out "$FINAL/model/t2_v2" --model-dir "$A_DIR"
```

- [ ] 28개 폴더, 각 input_record.json, select_raw.txt/box_raw.txt 또는 failure 기록, requests.json, run_meta.json, input_summary.json 확인. 최초 응답만 보관. 12/9까지 혜승님에게 "$FINAL/model/t2_v2" 전달.
- [ ] 기존 4개 영상은 Dev 진단. 관찰 시점 대상 선택·위치 특정과 실제 미래 위치 예측 구분.

## 3. 독립 Test 실제 비교 (12/8 저녁~12/9)

- [ ] 혜승님이 core instance freeze 이후 "$FINAL/test_manifest.json" 발행. 입력 전용이며 상대경로와 이미지 hash만 포함. GT 파일 및 사람 검수본은 받지 말고 실행.

```bash
"$PY" -m ai_model.track1.run_final_comparison \
  --manifest "$FINAL/test_manifest.json" --images-root "$IMAGE_ROOT" --check-only
"$PY" -m ai_model.track1.run_final_comparison \
  --manifest "$FINAL/test_manifest.json" --images-root "$IMAGE_ROOT" \
  --model-dir "$A_DIR" --model-id "$A_ID" --revision "$A_REV" \
  --run-id final_t1_model_a --out "$FINAL/model/test_a"
"$PY" -m ai_model.track1.run_final_comparison \
  --manifest "$FINAL/test_manifest.json" --images-root "$IMAGE_ROOT" \
  --model-dir "$B_DIR" --model-id "$B_ID" --revision "$B_REV" \
  --run-id final_t1_model_b --out "$FINAL/model/test_b"
find "$FINAL/model/test_a/predictions" -name '*.json' -type f | wc -l
find "$FINAL/model/test_b/predictions" -name '*.json' -type f | wc -l
```

- [ ] manifest 문항 수와 두 prediction 수 일치(10~12장 x 2). no repair, 실패 포함. Test 결과 보고 프롬프트 변경 금지. 중간 중단/호환 문제는 PM에게 즉시 공유. 성공만 골라내지 않기.
- [ ] 혜승님에게 test_a/test_b 경로 전달. 실제 두 모델 비교 결과와 오류(누락, 클래스, 좌표, 코드펜스, 근거 ID 등) 분석 후 유경님에게 제공.

## 4. 최종 인계

- [ ] docs/final/2026-12-06/model_result.md에 실제 model id/revision/quantization/GPU/프롬프트·manifest hash/실행 시간/정상·오류 개수/실험 경로/취약 사례를 기록.
- [ ] 승인된 내부 저장소에 실제 원시 결과 보존, 원천 이미지/영상이나 GT는 Git 업로드 금지. 12/9 18시 인계, 12/10 12시 최종 점검.

```bash
git status --short
git add docs/final/2026-12-06/model_result.md
git diff --cached --stat
git commit -m "Finalize pretrained VLM comparison experiment"
git push -u origin work/model-final-1210
```

QLoRA 기존 구현/초기 smoke 기록 보존. 독립 Train 및 GPU 시간이 남을 때만 추가 학습. 이번 최종 핵심은 모델 개선 수치가 아니라 동일 벤치마크의 실제 모델 비교와 취약점 파악.
