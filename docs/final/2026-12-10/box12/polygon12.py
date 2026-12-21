"""Rebuild private polygon candidates from the fixed twelve-scene review."""
from make_instances import *
from benchmark_expand.build import objects
import tempfile,zipfile,subprocess,argparse

# Visual proposals on 960 x 540 review frames. Never infer a foot point.
draw={
1:dict(L01_1=[(251,192),(263,182),(259,207),(261,244),(252,244),(250,213)]),
3:dict(R1_ai_draft_2=[(661,229),(665,229),(670,276),(677,281),(647,281),(649,277),(652,276)],
 R1_ai_draft_3=[(779,258),(784,259),(790,325),(798,331),(797,335),(758,332),(761,326),(765,325)],
 R2_ai_draft_5=[(54,353.5),(97.5,326.5),(139.5,307),(141,334),(101.5,358),(54,387.5)]),
4:dict(T04=[(338,209),(498,208),(514,220),(431,224),(319,221)]),
5:dict(reg_occ_lat_1=[(649,161),(664,160),(664,205),(659,227),(661,249),(650,252)]),
6:dict(reg_occ_lat_3=[(343,196),(356,196),(360,223),(355,243),(344,248),(349,224)],
 reg_occ_lat_4=[(572,186),(581,184),(575,204),(581,249),(589,264),(578,268),(568,207)]),
8:dict(C08=[(475,281),(478,278),(481,274),(492,274),(497,278),(500,281),(499,293),(476,293)]),
9:dict(reg_occ_lat_2=[(339,330),(351,331),(359,350),(355,378),(348,413),(336,416),(344,380),(347,353)]),
11:dict(obj_new_3=[(502,289),(504,289),(505,293),(507,295),(506,302),(506,314),(504,314),(503,305),(501,314),(500,314),(500,302),(499,295),(502,292)],
 P11_back=[(507,293),(509,293),(510,295),(511.5,296),(510,302),(510,308),(508.8,308),(508.5,303),(507,310),(506.5,310),(507.5,301),(506.8,297)]),
12:dict(T12=[(405,306),(542,305),(558,316),(480,320),(390,317)],
 L12_1=[(249,329),(261,329),(247,342),(244,360),(248,366),(238,373),(237,347)],
 L12_2=[(600,322),(611,322),(603,335),(601,374),(612,387),(600,392),(594,371),(596,334)])}
notes[0]='L1을 O3 왼쪽 세로 모서리에 맞췄습니다. 오른쪽 화물차 뒤에 진입로가 보이는지 확인해 주세요.'
notes[1]='S441372는 진행 영역 비점유로 제외했습니다. 연결부 판정은 불확실로 유지했습니다.'
notes[2]='C1을 왼쪽 주차 진입면의 보이는 구간으로 좁혔습니다. 오른쪽 콘 두 개의 밑면도 확인해 주세요.'

def area(p):
 return abs(sum(x*v-y*u for (x,y),(u,v) in zip(p,p[1:]+p[:1])))/2

def split(p):
 # Separate loops at shared vertices. Drop retraced lines without area.
 seen={}
 for j,v in enumerate(p):
  if tuple(v) in seen:
   i=seen[tuple(v)]
   yield from split(p[i:j])
   yield from split(p[:i]+p[j:])
   return
  seen[tuple(v)]=j
 if len(p)>=3 and area(p)>1e-12:
  if not simple_polygon(p):
   # Insert the crossing on both edges, then split into simple rings.
   def det(a,b):return a[0]*b[1]-a[1]*b[0]
   def sub(a,b):return [a[0]-b[0],a[1]-b[1]]
   for i,a in enumerate(p):
    u=sub(p[(i+1)%len(p)],a)
    for j in range(i+2,len(p)):
     if i==0 and j==len(p)-1:continue
     b=p[j];v=sub(p[(j+1)%len(p)],b);den=det(u,v)
     if abs(den)<1e-15:continue
     t=det(sub(b,a),v)/den;s=det(sub(b,a),u)/den
     if min(t,s)>=-1e-10 and max(t,s)<=1+1e-10:
      m=[a[h]+t*u[h] for h in range(2)]
      for end in (a,b,p[i+1],p[(j+1)%len(p)]):
       if max(map(abs,sub(m,end)))<1e-10:m=end
      yield from split([m]+p[i+1:j+1])
      yield from split([m]+p[j+1:]+p[:i+1])
      return
   raise ValueError('unresolved source outline')
  yield p

def bounds(parts):
 x,y=zip(*(v for p in parts for v in p))
 return [min(x),min(y),max(x),max(y)]
def read(p):return list(map(json.loads,p.read_text().splitlines()))
def run(f,out,model=None):
 inp={v['item_id']:v for v in json.loads((f/'diagnostic_input.json').read_text())['items']}
 with tempfile.TemporaryDirectory() as tmp:
  d=Path(tmp)/'prior'
  build(f/'consensus_proposal.jsonl',d)
  subprocess.run([sys.executable,str(Path(__file__).with_name('source_audit.py')),str(f/'test_review_blank.html'),str(d)],check=True)
  audit=list(csv.DictReader((d/'source_audit.csv').open(encoding='utf-8-sig')))
  rows=read(d/'consensus_candidate.jsonl')
 z=zipfile.ZipFile(f/'Polygon12.zip')
 assert len(z.namelist())==12 and set(z.namelist())=={w['item_id']+'.json' for w in rows}
 geom=[];screen=[]
 for n,w in enumerate(rows,1):
  iid=w['item_id'];r=w['reference'];e=w['editor']
  j=json.loads(z.read(iid+'.json'));im=j['images'][0]
  assert (im['width'],im['height'])==(1920,1080) and Path(inp[iid]['image_relpath']).name==j['png_filename']==Path(im['file_name']).name
  assert inp[iid]['image_sha256']==w['image_sha256']
  src={str(o['id']):o for o in objects(j,1920,1080,True)}
  def rings(k):
   parts=sorted([q for p in src[k]['rings'] for q in split(p)],key=area,reverse=True)
   if not parts:raise ValueError(k)
   return parts
  w.update(annotator='AI-assisted Polygon proposal v4')
  w['provenance'].update(note=notes[n-1],geometry_file='geometry.jsonl',multipart_policy='largest in legacy polygon field, union bounds for Box, all parts in geometry.jsonl')
  if n==2:
   assert 'F_441372' not in r['relations']['R1']['object_ids']
   w['provenance']['S441372']='PM 비점유 판정'
  for a in audit:
   if int(a['scene'])!=n:continue
   k=a['source_id']
   if n==2 and k=='441372':a.update(screen='excluded_pm',note='진행 영역 비점유')
   if a['screen']=='inspect':screen.append(dict(scene=n,item_id=iid,id='S'+k,note=a['note'],parts=rings(k)))
  inst={v['id']:v for v in e['instances']}
  assert set(draw.get(n,{}))<=inst.keys()
  count=Counter()
  for v in r['objects']+r['regions']:
   k=v.get('object_id',v.get('region_id'));u=inst[k];rel=u['field']
   prefix=dict(R1='O',R2='C',R3='L',lateral_occlusion='L')[rel];count[prefix]+=1
   if k.startswith('F_'):
    parts=rings(k[2:]);origin='AIHub'
    assert max(abs(a-b) for a,b in zip(src[k[2:]]['box'],v['bbox_xyxy_norm']))<.003
   elif k in draw.get(n,{}):
    parts=[[[x/960,y/540] for x,y in draw[n][k]]];origin='visual_revision'
   else:parts=[u['polygon']];origin='prior_region'
   assert all(simple_polygon(p) for p in parts)
   box=bounds(parts);assert valid_box(box)
   v.update(polygon_xy_norm=parts[0],bbox_xyxy_norm=box,polygon_reviewed=False)
   u['polygon']=parts[0]
   geom.append(dict(scene=n,item_id=iid,label=prefix+str(count[prefix]),id=k,field=rel,origin=origin,parts=parts,bbox=box,multipart=len(parts)>1))
  assert not check_reference(r,{iid:w}),check_reference(r,{iid:w})
  assert r['annotation_status']=='Draft' and not r['instance_reviewed_fields']
 assert len(geom)==81 and len(screen)==24
 out.mkdir(parents=True,exist_ok=False)
 refs=[w['reference'] for w in rows]
 for name,data in [('consensus_candidate',rows),('references_draft',refs),('geometry',geom),('inspect_only',screen)]:save(out/(name+'.jsonl'),data)
 with (out/'source_audit.csv').open('x',encoding='utf-8-sig',newline='') as h:
  writer=csv.DictWriter(h,fieldnames=audit[0]);writer.writeheader();writer.writerows(audit)
 with (out/'boxes.csv').open('x',encoding='utf-8-sig',newline='') as h:
  writer=csv.writer(h);writer.writerow('scene item_id label id field origin parts x1 y1 x2 y2'.split())
  for a in geom:writer.writerow([a[k] for k in 'scene item_id label id field origin'.split()]+[len(a['parts']),*a['bbox']])
 print(Counter(a['origin'] for a in geom),[(a['id'],len(a['parts'])) for a in geom if a['multipart']])
 if model:diagnostic(refs,model,out)
if __name__=='__main__':
 os.umask(0o077)
 parser=argparse.ArgumentParser()
 parser.add_argument('root',type=Path);parser.add_argument('output',type=Path);parser.add_argument('--model-root',type=Path)
 args=parser.parse_args();run(args.root,args.output,args.model_root)
