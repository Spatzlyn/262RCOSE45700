"""Private evidence export. Read only the specified experiment and local API."""
import argparse,csv,hashlib,html,io,json,os,shutil,subprocess,sys,urllib.request,zipfile
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import av
from benchmark_expand.validation.verify_dev import box,decode,iou
from benchmark_expand.diagnosis.check import validate
P=argparse.ArgumentParser()
P.add_argument('out',type=Path)
P.add_argument('--preview',type=Path)
P.add_argument('--base',type=Path,default=Path('/data/aihub_71784/final_1210'))
P.add_argument('--videos',type=Path,default=Path('/data/aihub_597/2.Validation'))
P.add_argument('--api',default='http://127.0.0.1:8888')
a=P.parse_args();F=a.base;D=a.preview or F/'validation_v2';O=a.out
O.mkdir(parents=True,exist_ok=False)
issues=[];counts={};cards=[]
def read(f):return json.loads(f.read_text(encoding='utf-8-sig'))
def path(name):
 f=O/name;f.parent.mkdir(parents=True,exist_ok=True);return f
def save(f,x):path(f).write_text(json.dumps(x,ensure_ascii=False,indent=2))
def err(k,e):issues.append(str(k)+' '+repr(e));print('CHECK',issues[-1],flush=True)
def check(k,n,want):
 counts[k]=n
 if n!=want:err(k,'expected '+str(want)+', found '+str(n))
def attempt(k,fn):
 try:fn()
 except Exception as e:err(k,e)
def sha(f):
 h=hashlib.sha256()
 with f.open('rb') as stream:
  for chunk in iter(lambda:stream.read(1048576),b''):h.update(chunk)
 return h.hexdigest()
def table(name,rows):
 if not rows:return
 with path(name).open('w',newline='',encoding='utf-8-sig') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def font(n):
 try:return ImageFont.truetype('DejaVuSans.ttf',n)
 except OSError:return ImageFont.load_default()
def draw(im,b,c,label,norm=False,poly=False):
 w,h=im.size;u,v=(w,h) if norm else (1,1);pen=ImageDraw.Draw(im);lw=max(2,w//400)
 if poly:
  q=[(round(x*w),round(y*h)) for x,y in b];pen.line(q+[q[0]],fill=c,width=lw);x,y=min(q)
 else:
  x,y,r,s=b;x,y=x*u,y*v;pen.rectangle((x,y,r*u,s*v),outline=c,width=lw)
 if label:
  ft=font(max(15,w//65));y=max(0,y-w//45);pen.rectangle(pen.textbbox((x,y),label,font=ft),fill='#101c29');pen.text((x,y),label,font=ft,fill=c)
def panel(folder,label,imgs):
 tiles=[]
 for name,im in imgs:
  sm=im.copy();sm.thumbnail((960,620));tile=Image.new('RGB',(960,sm.height+52),'#122b40');tile.paste(sm,(0,52));ImageDraw.Draw(tile).text((18,9),name,font=font(23),fill='white');tiles.append(tile)
 result=Image.new('RGB',(960*len(tiles),tiles[0].height))
 for j,x in enumerate(tiles):result.paste(x,(960*j,0))
 result.save(path(folder+'/compare.jpg'),quality=95)
 result.thumbnail((700,380));result.save(path(folder+'/thumb.jpg'),quality=85)
 cards.append((folder,label))
green='#32ef9d';red='#ff5151';yellow='#ffd33c';cyan='#40d6ff'
def photos(group,ls,gt):
 rows=[];print('Photos',group,len(ls),flush=True)
 for j,x in enumerate(ls,1):
  if j%10==0:print(group,j,len(ls),flush=True)
  i=x['item_id'];folder='photos/'+group+'/'+('%03d'%j)
  try:
   f=D/f'{j:03}.jpg' if a.preview else F.parent/'images'/x['image_relpath']
   if not a.preview and sha(f)!=x['image_sha256']:raise ValueError('image digest')
   if not a.preview:
    lab=F.parent/'labels'/(x['image_relpath']+'.json')
    if lab.exists():shutil.copyfile(lab,path(folder+'/source_label.json'))
    else:err(folder,'source label missing')
   shutil.copyfile(f,path(folder+'/original'+f.suffix))
   im=Image.open(f).convert('RGB');t=gt[i]
   if t.get('decision','keep')!='keep':
    save(folder+'/HELD.json',t);continue
   states=lambda s:'/'.join(str(s.get(r,'-')) for r in ['R1','R2','R3'])
   pair=[];row=dict(number=j,id=i,truth=states(t),file=x['image_relpath'])
   for k,model in [('a','Gemma 4'),('b','Gemma 3')]:
    raw=read(D/'photo_runs'/group/k/'revised'/(i+'.1.json'));q=validate(raw)
    if raw['input_sha256']!=x['image_sha256']:raise ValueError('response digest')
    save(folder+'/'+k+'.json',raw);img=im.copy()
    if q['valid']:
     for z in q['parsed']['objects']:draw(img,z['box'],yellow,z['class'],True)
    row[k]=states(q['states']);row[k+'_valid']=q['valid']
    img.save(path(folder+'/'+k+'.png'))
    pair.append((model+'    R1/R2/R3  '+row[k]+('' if q['valid'] else '    invalid format'),img))
   save(folder+'/review.json',t);panel(folder,f'{group} {j:03} | GT {row["truth"]} | A {row["a"]} | B {row["b"]}',pair);rows.append(row)
  except Exception as e:err(folder,e)
 table('photos/'+group+'/index.csv',rows);check(group,len(rows),104 if group=='new120' else 99)
 for k,expected in [('a',235 if group=='new120' else 221),('b',195 if group=='new120' else 175)]:
  check(group+'_'+k+'_hits',sum(x==y for r in rows for x,y in zip(r['truth'].split('/'),r[k].split('/'))),expected)
def devphotos():
 ls=[];gt={}
 for part in ('base50','contrast50'):
  q=F/'benchmark_expansion/human100_c17b163d90ae523d'/part/'sealed'
  ls+=read(q/'inputs.json')['items'];gt.update(read(q/'states.json')['states'])
 photos('dev99',ls,gt)
def videos(group):
 print('Videos',group,flush=True)
 src=D/'new_video' if group=='new_video' else F/'track2_expansion/reviewed20'
 ts=read(src/'input_all.json')['items']
 refs=read(src/'refs.json') if group=='new_video' else list(map(json.loads,(src/'store/track2/references.jsonl').read_text().splitlines()))
 refs={x['item_id']:x for x in refs};rows=[];copied=set()
 for t in ts:
  i=t['item_id'];assert Path(i).name==i and i not in ('.','..');folder='video/'+group+'/'+i
  try:
   print(group,i,flush=True)
   ref=refs[i];f=D/(i[1:3]+'.mp4') if a.preview else a.videos/t['video_relpath']
   idx=t['decision_frame_index'];run=D/'video_runs'/group
   if not a.preview and sha(f)!=read(run/'single'/i/'box1.json')['audit']['video_sha256']:raise ValueError('video digest')
   if f not in copied:
    shutil.copyfile(f,path('video/'+group+'/full_private/'+f.name));copied.add(f)
   with av.open(str(f)) as clip:
    for n,fr in enumerate(clip.decode(video=0)):
     if n==0:start=float(fr.time)
     if n==idx:break
    if n!=idx or abs(float(fr.time)-start-t['decision_time_s'])>.01:raise ValueError('frame time')
    im=fr.to_image().convert('RGB')
   im.save(path(folder+'/original.png'))
   scale=lambda b:[x*im.width/t['width'] if j%2==0 else x*im.height/t['height'] for j,x in enumerate(b)]
   marked=im.copy()
   for c in t['candidates']:draw(marked,scale(c['bbox_xyxy_px']),yellow,str(c['candidate_id']))
   marked.save(path(folder+'/candidates.png'))
   gt=ref['target_box_xyxy_px'];row=dict(item=i,clip=t['clip_id'],frame_zero=idx,frame_one=idx+1,seconds_to_contact=round(ref['event_time_s']-t['decision_time_s'],4),candidates=len(t['candidates']),target=ref['target_candidate_ids'][0])
   pair=[];data=dict(input=t,reference=ref)
   for mode in ['single','history']:
    z=run/mode/i;r=read(z/'box1.json');s=read(z/'select1.json');b,status=box(r['raw'],t)
    if max(r['audit']['frame_indices'])!=idx:raise ValueError('input cutoff')
    sel=decode(s['raw'],'select',t);score=iou(b,gt) if b else 0
    row[mode+'_id']=sel;row[mode+'_iou']=round(score,6);row[mode+'_hit']=int(score>=.5);row[mode+'_status']=status
    data[mode]=dict(location=r,selection=s,normalized_xyxy_px=b)
    img=im.copy();draw(img,scale(gt),green,'GT')
    if b:draw(img,scale(b),red,'Pred')
    img.save(path(folder+'/'+mode+'.png'))
    pair.append((mode+'    ID '+str(sel)+'    IoU %.3f'%score+('' if b else '    no valid box'),img))
   save(folder+'/evidence.json',data)
   panel(folder,i+' | GT ID '+str(row['target'])+' | '+str(row['candidates'])+' candidates | '+str(row['seconds_to_contact'])+' s before contact',pair)
   rows.append(row)
   subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-i',str(f),'-map','0:v:0','-an','-vf',f'trim=end_frame={idx+1},setpts=PTS-STARTPTS','-vsync','0','-c:v','libx264','-threads','2','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(path(folder+'/until_decision.mp4'))],check=True)
  except Exception as e:err(folder,e)
 table('video/'+group+'/index.csv',rows);new=group=='new_video';check(group,len(rows),12 if new else 20)
 check(group+'_clips',len(copied),5 if new else 8)
 for mode,exp in [('single',4 if new else 11),('history',0 if new else 2)]:check(group+'_'+mode,sum(r[mode+'_hit'] for r in rows),exp)
def api():
 def get(p):
  if not p.startswith('/api/'):raise ValueError(p)
  with urllib.request.urlopen(a.api+p,timeout=25) as r:return r.read()
 for p,name in [('/api/experiments/final_1210_validation','experiment'),('/api/instances/compare?base=kakao_diag_a&target=kakao_diag_b','comparison')]:
  attempt(name,lambda:save('api/'+name+'.json',json.loads(get(p))))
 def operating():
  prefix='/api/track2/runs/expansion20/'
  save('api/expansion20/report.json',json.loads(get(prefix+'report')))
  items=json.loads(get(prefix+'items'));save('api/expansion20/items.json',items)
  for item in items['items']:
   i=item['item_id']
   if Path(i).name!=i:raise ValueError(i)
   save('api/expansion20/'+i+'.json',json.loads(get(prefix+'items/'+i)))
 attempt('operating run',operating)
 pairs={}
 for k in 'ab':
  run=json.loads(get('/api/instances/runs/kakao_diag_'+k));save('api/'+k+'.json',run)
  check('instances_'+k,len(run['items']),12)
  for it in run['items']:
   i=it['item_id'];assert Path(i).name==i and i not in ('.','..');folder='detail/'+i
   try:
    raw=get(it['image_url']);im=Image.open(io.BytesIO(raw)).convert('RGB');path(folder+'/original.'+Image.open(io.BytesIO(raw)).format.lower()).write_bytes(raw)
    if it.get('driving_area'):draw(im,it['driving_area'],cyan,'D',poly=True)
    im.save(path(folder+'/D.png'));allim=im.copy()
    for o in it.get('attention') or []:
     if o.get('bbox_xyxy_norm'):draw(allim,o['bbox_xyxy_norm'],'#ff9933','Attention',True)
    for rel,r in it['relations'].items():
     layer=im.copy()
     for v in r['instances']:
      for field in ('reference','prediction'):
       o=v.get(field)
       if not o:continue
       col=yellow if field=='prediction' else green if v['status']=='TP' else red
       polys=o.get('parts') or [o]
       shapes=[part.get('polygon_xy_norm') or part.get('points') for part in polys if isinstance(part,dict)]
       for pic in [layer,allim]:
        if any(shapes):
         for pts in shapes:
          if pts:draw(pic,pts,col,rel,poly=True)
        elif o.get('bbox_xyxy_norm'):draw(pic,o['bbox_xyxy_norm'],col,rel,True)
     layer.save(path(folder+'/'+k+'_'+rel+'.png'))
    allim.save(path(folder+'/'+k+'.png'));pairs.setdefault(i,[]).append(('Gemma '+('4' if k=='a' else '3'),allim))
   except Exception as e:err(folder,e)
 for i,pair in pairs.items():
  if len(pair)==2:panel('detail/'+i,'Partial diagnostic | '+i,pair)
 check('detail_pairs',sum(len(p)==2 for p in pairs.values()),12)
if not a.preview:
 for q in sorted(F.glob('polygon12-reviewed.*')):
  for name in ['geometry.jsonl','attention.jsonl','references_reviewed.jsonl','scope.jsonl','boxes.csv']:
   if (q/name).is_file():shutil.copyfile(q/name,path('records/'+q.name+'/'+name))
 attempt('API',api)
 attempt('dev photos',devphotos)
 attempt('development videos',lambda:videos('reviewed20'))
 for name in ['dev_results.zip','newphotos_results.zip','scorephotos_results.zip','newvideos_results.zip','approved120.json','approved_video.json','new120.json','modelcheck.log']:
  attempt(name,lambda:shutil.copyfile(D/name,path('records/'+name)))
 attempt('ablation',lambda:shutil.copytree(D/'ablation_1210_v1',O/'records/ablation'))
attempt('new photos',lambda:photos('new120',read(D/('index.json' if a.preview else 'new120.json')),read(D/'approved120.json')['answers']))
attempt('transfer videos',lambda:videos('new_video'))
save('CHECK.json',dict(preview=bool(a.preview),counts=counts,issues=issues))
s="""<!doctype html><meta charset=utf-8><title>Team 1</title><style>body{max-width:1100px;margin:auto;font:17px/1.6 sans-serif;color:#153049}article{padding:16px 0;border-bottom:1px solid #ccc}img{max-width:100%}</style><h1>장면별 자료</h1><a href="CHECK.json">수량과 누락 확인</a><p>내부 검토용. 외부 전시 전 이용 범위와 식별 정보를 확인하세요. full_private는 판단 이후까지 포함하는 원본 또는 검토용 영상입니다. 모델 관측 범위는 evidence.json을 확인하세요.</p><p>영상은 초록 정답, 빨강 예측입니다. 후보 선택과 위치는 별도 호출입니다. 위치는 구조 정리 후 첫 응답입니다. 사진은 수정 첫 응답이며 노란 상자는 유효한 응답의 모델 예측입니다. P 있음, A 없음, U 불확실 순으로 해석하세요. 상세 12장은 파랑 진행 영역, 초록 일치 정답, 빨강 누락 정답, 노랑 예측, 주황 주의 대상입니다. 보류·주의 대상은 API 기록을 함께 확인하세요.</p>"""
if a.preview:s+='<p>검토용 축소본입니다. 인쇄 시 AWS 원본을 권장합니다.</p>'
for folder,label in sorted(cards,key=lambda x:(not x[0].startswith('detail'),not x[0].startswith('video'),x[0])):
 links=' '.join(f'<a href="{folder}/{f.name}">{f.name}</a>' for f in sorted((O/folder).iterdir()) if f.name!='thumb.jpg')
 s+=f'<article>{html.escape(label)}<br><a href="{folder}/compare.jpg"><img loading="lazy" src="{folder}/thumb.jpg"></a><br>{links}</article>'
path('INDEX.html').write_text(s)
print(counts,'CHECK items',len(issues),flush=True)
if not a.preview:
 with path('SHA256SUMS').open('w') as w:
  for f in sorted(O.rglob('*')):
   if f.is_file() and f.name!='SHA256SUMS':print(sha(f),f.relative_to(O),sep='  ',file=w)
 archive=shutil.make_archive(str(O),'zip',root_dir=O.parent,base_dir=O.name)
 with zipfile.ZipFile(archive) as z:
  if z.testzip():raise RuntimeError('ZIP CRC')
 print('SAVED',archive,sha(Path(archive)))
if issues:sys.exit(2)
