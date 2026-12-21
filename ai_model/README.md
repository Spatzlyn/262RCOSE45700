# 모델 · 하경흠

이 폴더에는 팀원이 제출한 기존 실제 Base 추론 코드와 현재 v1.1 개정 프롬프트 명세를 함께 보존한다.

- [기존 추론 패키지](inference/README_ko.md) / [실제 Base 결과와 원시 출력](../docs/model/pilot_1115/) (`work/model-1115` 14f110c).
- [기존 A/B 계획과 오류 분석](../docs/model/pilot_1122/): v1.0 기준 참고자료.
- [v1.1 프롬프트 작성 명세](MODEL_PROMPT_v11.md) / [예측 스키마](../backend/scorer/v11/prediction.schema.json).
- API와 GPU 워커가 읽는 실제 파일: [prompt_v11_a](../backend/worker/prompts/prompt_v11_a/), [prompt_v11_b](../backend/worker/prompts/prompt_v11_b/), [worker.py](../backend/worker/worker.py). 중복 파일에 의해 프롬프트가 어긋나지 않도록 운영 코드 위치를 단일 원본으로 유지한다.

2026-12-02: v1.1 A/B 및 형식·근거 ID 보완 Rev6의 실제 Pilot 6장 출력은 [Track 1 인계](track1/파일럿_6건_채점_인계_20261125/)에 있다. [Track 2 28시점 결과](track2/판단시점_28건_예측결과_인계/)도 보존하며, [v2 runner](track2/run_track2_v2.py)는 첫 응답 및 정확한 프레임 인덱스 검증을 추가했다. Preview는 실제 추론 결과가 아니고 기존 v1.0과 v1.1 점수를 섞지 않는다. v2 원본 영상 GPU 재추론 및 독립 Train QLoRA는 별도 작업이며, 최신 수치와 절차는 [통합 제출 보고서](../docs/final/2026-12-02/PROJECT_STATUS.md)를 참조한다.
