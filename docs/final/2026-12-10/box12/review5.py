"""Apply PM review to a fresh v4 build without modifying source data."""
from polygon12 import *
from polygon12 import split
msg={
3:'C1은 흰 차 뒤쪽부터 트럭 쪽까지 보이는 두 구간입니다. 검은 승용차에 가린 부분은 비워 두었습니다.',
4:'C3은 왼쪽 주차면과 도로가 이어지는 경계입니다. H1은 진출 가능 차량이며 현재 진행 영역 점유는 미확정입니다.',
10:'오른쪽 H1·H2는 가까운 보행자입니다. 발이 화면 밖이라 점유는 미확정이지만 두 사람 모두 우선 확인 대상으로 표시했습니다.',
11:'H1은 앞쪽 보행자의 발이 노란 선에 걸쳐 있습니다. H2는 발이 가려져 같은 위치인지 판단하기 어렵습니다.'}
alerts={4:[('470674','parking_access','주차면에서 도로로 진출 가능')],10:[('290766','feet_out_of_frame','흰 옷 보행자, 접지 미관측'),('290767','feet_out_of_frame','오른쪽 가장자리 보행자, 접지 미관측')],11:[('72142','boundary_contact','앞사람 발이 황색선에 닿음. 진행 영역 안쪽 침범 미확정'),('72143','feet_occluded','뒤쪽 사람의 발이 가려짐')]}
def poly(points):return [[x/1920,y/1080] for x,y in points]
def revise(f,out,model=None):
 with tempfile.TemporaryDirectory() as tmp:
  d=Path(tmp)/'base'
  run(f,d)
  rows=read(d/'consensus_candidate.jsonl');g=read(d/'geometry.jsonl');ss=read(d/'inspect_only.jsonl')
  audit=list(csv.DictReader((d/'source_audit.csv').open(encoding='utf-8-sig')))
 z=zipfile.ZipFile(f/'Polygon12.zip');haz=[];changes=[]
 for n,w in enumerate(rows,1):
  iid=w['item_id'];r=w['reference'];e=w['editor'];before={k:v['state'] for k,v in r['relations'].items()}
  w['annotator']='AI-assisted geometry v5 with PM review'
  w['provenance'].update(pm_feedback=msg.get(n,'추가 수정 요청 없음'),attention_file='attention.jsonl',independent_instance_agreement=False)
  if n in msg:
   w['provenance']['note']=msg[n]
   for k,v in {**r['relations'],**r['context']}.items():
    if v['reason'].startswith('기존 상태 유지'):
     v['reason']=k+' 기존 판정 유지. '+msg[n]
     if k in e['states']:e['states'][k]['reason']=v['reason']
  if n in (3,4):
   if n==3:
    parts=[poly([(108,681),(182,651),(280,611),(280,631),(191,681),(103,742)]),
           poly([(514,503),(604,456),(650,437),(651,454),(574,496),(517,528)])]
    key='R2_ai_draft_5';a=next(t for t in g if t['scene']==n and t['id']==key)
    reg=next(t for t in r['regions'] if t['region_id']==key)
    ed=next(t for t in e['instances'] if t['id']==key)
   else:
    parts=[poly([(509,557),(542,557),(388,825),(345,825)])]
    key='parking_access_04';a=dict(scene=n,item_id=iid,label='C3',id=key,field='R2');g.append(a)
    reg=dict(r['regions'][0],region_id=key);r['regions'].append(reg)
    ed=dict(id=key,field='R2',anchor=None,**{'class':'unknown'});e['instances'].append(ed)
    r['relations']['R2']['region_ids'].append(key)
   box=bounds(parts);a.update(parts=parts,origin='visual_revision',bbox=box,multipart=len(parts)>1)
   reg.update(polygon_xy_norm=parts[0],bbox_xyxy_norm=box);ed.update(polygon=parts[0])
   changes.append(dict(scene=n,label=a['label'],note=msg[n],parts=len(parts)))
  if n in alerts:
   src={str(o['id']):o for o in objects(json.loads(z.read(iid+'.json')),1920,1080,True)}
   for idx,(k,kind,note) in enumerate(alerts[n],1):
    parts=[q for p in src[k]['rings'] for q in split(p)]
    assert parts and 'F_'+k not in r['relations']['R1']['object_ids']
    haz.append(dict(scene=n,item_id=iid,label='H'+str(idx),id='F_'+k,source_id=k,category='vehicle' if n==4 else 'pedestrian',observation=kind,priority_review=True,occupancy='unknown',scored=False,note=note,parts=parts,bbox=bounds(parts)))
    ss=[t for t in ss if not(t['scene']==n and t['id']=='S'+k)]
    for t in audit:
     if int(t['scene'])==n and t['source_id']==k:t.update(screen='attention_only',note=note)
  assert before=={k:v['state'] for k,v in r['relations'].items()}
  assert not check_reference(r,{iid:w}),check_reference(r,{iid:w})
  for v in r['objects']+r['regions']:
   key=v.get('object_id',v.get('region_id'))
   a,=[t for t in g if t['scene']==n and t['id']==key]
   assert all(simple_polygon(p) for p in a['parts']) and bounds(a['parts'])==v['bbox_xyxy_norm']
 assert (len(g),len(ss),len(haz))==(82,20,5)
 g.sort(key=lambda t:t['scene'])
 refs=[w['reference'] for w in rows]
 out.mkdir(parents=True,exist_ok=False)
 for name,data in [('consensus_candidate',rows),('references_draft',refs),('geometry',g),('inspect_only',ss),('attention',haz),('changes',changes)]:save(out/(name+'.jsonl'),data)
 with (out/'source_audit.csv').open('x',encoding='utf-8-sig',newline='') as h:
  writer=csv.DictWriter(h,fieldnames=audit[0]);writer.writeheader();writer.writerows(audit)
 with (out/'boxes.csv').open('x',encoding='utf-8-sig',newline='') as h:
  writer=csv.writer(h);writer.writerow('scene item_id label id field origin parts x1 y1 x2 y2'.split())
  for a in g:writer.writerow([a[k] for k in 'scene item_id label id field origin'.split()]+[len(a['parts']),*a['bbox']])
 print('v5',len(g),'evidence',len(haz),'attention',len(ss),'screen only')
 if model:diagnostic(refs,model,out)
if __name__=='__main__':
 os.umask(0o077)
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('output',type=Path);p.add_argument('--model-root',type=Path)
 a=p.parse_args();revise(a.root,a.output,a.model_root)
