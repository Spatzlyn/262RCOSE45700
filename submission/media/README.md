# 포스터와 보고서 자료 보관

AWS에서 저장소 루트의 `bash submission/media/run.sh` 실행. 팀의 기존 추론 환경, 실험 폴더, ffmpeg, 로컬 API 8888을 사용한다. 별도 포트는 TEAM1_API로 지정한다. 추론과 API 쓰기 요청은 없다. 매번 새 폴더에 저장한다. 압축과 원본이 함께 남으므로 실행 전에 여유 공간을 확인한다.

- photos/dev99, new120에 사진 원본, 원천 라벨, 두 모델의 수정 첫 응답과 비교 그림을 저장한다. 신규 보류 16장의 원본은 보존하고 비교에서 제외한다. 사진 노란 Box는 모델이 제시한 위치다. 상세 GT와의 일치 판정을 뜻하지 않는다.
- detail에는 두 운영 Run의 상세 12장, D, 관계별 근거와 비교 그림을 저장한다. API에 제공된 다각형을 우선하며 없으면 외접 Box를 쓴다. 위치 제외 근거는 API JSON에서 확인한다. 별도 geometry 파일은 지정된 polygon12-reviewed.* 폴더가 있는 경우에만 복사한다.
- video에는 개발 20시점과 추가 12시점의 원본, 후보, 직접 위치 비교, 판단 시점까지의 무음 영상, 비교표를 저장한다. 전체 영상은 full_private에 따로 둔다. until_decision은 관람용이며 실제 모델에 공급한 프레임 목록은 evidence.json의 audit 기록을 따른다.
- api와 records에는 조회 응답과 재검산용 실험 결과를 저장한다. 운영 Store 전체나 키, 가중치를 복제하지 않는다.
- INDEX.html에서 비교 장면을 찾는다. CHECK.json의 issues가 비어 있는지 확인한다. 일부 실패해도 가능한 결과는 저장한다. 원본 및 운영 기록은 제한 배포한다. 전시에는 얼굴·차량번호·주소·서버 정보를 확인한 사본을 사용한다.
- 차트는 별도 제공 자료다. 재생성은 matplotlib, openpyxl과 한글 글꼴이 있는 환경에서 `python submission/media/charts.py /tmp/charts /usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc` 실행. 집계 출처는 benchmark_expand/validation 및 diagnosis와 검토 일치율 기록이다.
