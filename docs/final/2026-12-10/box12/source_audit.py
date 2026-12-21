from make_instances import *
import re
s=Path(sys.argv[1]).read_text()
src=json.loads(re.search('id="source-reference">(.*?)</script>',s,re.S)[1])
root=Path(sys.argv[2])
special={441372:'끝 교차부가 D에 포함되는지 확인',470674:'주차선 안으로 보여 제외 제안',690635:'원천 이륜차. 동력 여부가 불명확해 기존 other 유지, 종류 확인',690624:'오른쪽 차량 바퀴와 연석 대조',503144:'차체 돌출과 바퀴 접지 구분',109884:'화면 오른쪽 잘린 이동수단 접지 불명',290766:'가까운 오른쪽 사람 발이 화면 밖',290767:'오른쪽 잘린 두 번째 사람 발이 화면 밖',72142:'가까운 사람 발과 노란 선 대조',72143:'가까운 사람 발과 노란 선 대조',306705:'오른쪽 차량 접지 확인'}
counts=Counter()
with (root/'source_audit.csv').open('x',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['scene','source_id','class','x1','y1','x2','y2','screen','note'])
 for i,l in enumerate((root/'references_draft.jsonl').read_text().splitlines(),1):
  r=json.loads(l);ids=r['relations']['R1']['object_ids']
  for k,c,b in src[r['item_id']]['boxes']:
   if 'F_'+str(k) in ids:status,note='linked','기존 점유 후보와 연결. 접지 승인 전'
   elif c in ['Crosswalk','Parking space','Speed bump']:status,note='road_feature','노면 시설'
   elif intersects(r['driving_area'],[b[0],.25*b[1]+.75*b[3],*b[2:]]):status,note='inspect','Box 하단 25%와 D 중첩. 바퀴·발 및 구획 경계 확인'
   else:status,note='outside_screen','하단 25% 중첩 없음. 실제 접지 미확정'
   w.writerow([i,k,c,*b,status,special.get(k,note)]);counts[status]+=1
print(counts)
