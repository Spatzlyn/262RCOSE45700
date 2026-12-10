"""Build private review inputs before viewing predictions."""
from .build import *
from .hundred import records,HERE,INDEX
import subprocess,sys
ROOT=Path('/data/aihub_71784')
F=ROOT/'final_1210'
B=F/'benchmark_expansion'
OUT=F/'validation_v2'
V=Path('/data/aihub_597/2.Validation')
OLD=set('160630 160908 170111 170913 190319 190407 191214 200709'.split())
def split(b):
    ids={a['id'] for _,_,_,a in records(b)}
    allrows=rows(b/'selected.jsonl')
    if len({r['recording'] for r in allrows})!=400 or len({r['image_sha256'] for r in allrows})!=400:raise ValueError('recording or image collision')
    return sorted([r for r in allrows if r['item_id'] not in ids],key=lambda r:hashlib.sha256(('1210-holdout-v1/'+r['recording']).encode()).digest())[:120]
def freeze(p,x):
    if p.exists() and read(p)!=x:raise ValueError('Changed manifest '+str(p))
    write(p,x)
def photos():
    ls=split(B)
    freeze(OUT/'new120.json',[{k:r[k] for k in ('item_id','image_relpath','image_sha256','recording','road','weather','time','camera')} for r in ls])
    with zipfile.ZipFile(OUT/'Photos120.part','w',zipfile.ZIP_DEFLATED) as z:
        z.write(OUT/'new120.json','index.json')
        for j,r in enumerate(ls,1):
            p=ROOT/'images'/r['image_relpath']
            if sha(p)!=r['image_sha256']:raise ValueError(p)
            with Image.open(p) as im:
                im.thumbnail((1440,810));buf=io.BytesIO();im.convert('RGB').save(buf,'JPEG',quality=88)
            z.writestr(f'{j:03}.jpg',buf.getvalue())
            z.write(B/'source'/(r['item_id']+'.json'),f'source/{j:03}.json')
    (OUT/'Photos120.part').replace(OUT/'Photos120.zip')
    print('READY Photos120.zip')
def groups():
    with (HERE.parent/'docs/final/2026-12-06/track2_visual_43.csv').open(encoding='utf-8-sig') as f:rs=list(csv.DictReader(f))
    seen=set();out=[]
    for r in rs:
        g=r['동일 사고 묶음']
        if set(g.split())&OLD or g in seen or r['화면 검토']=='중복':continue
        seen.add(g);out.append(r)
    if len(out)!=28:raise ValueError('Check incident groups')
    return out
def videos():
    import av
    src=V/'원천데이터_231108_add/VS_차대보행자_영상_횡단보도없음'
    lab=V/'라벨링데이터_231108_add/VL_차대보행자_이미지_횡단보도없음'
    info=[];bad=[]
    for j,r in enumerate(groups(),1):
        name=r['파일명'];p=src/(name+'.mp4');d=OUT/('clip%02d'%j);d.mkdir(exist_ok=True)
        try:
            labels={}
            for f in sorted((lab/name).glob('*.json')):
                a=read(f);n=int(a['sequence_frame_number'])
                if n in labels:raise ValueError('duplicate frame')
                boxes=[]
                for obj in a['objects']:
                    if obj['category']!='pedestrian':continue
                    x,y,w,h=obj['bbox'];boxes.append([x,y,x+w,y+h])
                labels[n]=sorted(boxes)
            if len(labels)!=int(r['전체 라벨']):raise ValueError('label count')
            with av.open(str(p)) as video:
                frames=[];size=None
                for frame in video.decode(video=0):
                    size=[frame.width,frame.height];frames.append(float(frame.time))
            if not frames or max(labels)>len(frames) or any(b<=a for a,b in zip(frames,frames[1:])):raise ValueError('frame alignment')
            times=[round(x-frames[0],7) for x in frames]
            subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-y','-i',str(p),'-map','0:v:0','-an','-vf','scale=640:-2','-vsync','0','-c:v','libx264','-crf','26',str(d/'silent.mp4')],check=True)
            with av.open(str(d/'silent.mp4')) as video:
                small=[float(f.time) for f in video.decode(video=0)]
            if len(small)!=len(times) or any(abs(t-small[0]-u)>.005 for t,u in zip(small,times)):raise ValueError('preview timestamps')
            info.append(dict(index=j,clip=name,group=r['동일 사고 묶음'],prior=r['화면 검토'],reason=r['판단 근거 및 확인 사항'],path=str(p.relative_to(V)),sha=sha(p),size=size,times=times,boxes={str(k):v for k,v in labels.items()}))
        except Exception as e:
            bad.append(dict(clip=name,error=str(e)));print('SKIPPED',bad[-1])
        print('Video',j,'/28',flush=True)
    freeze(OUT/'clips.json',dict(items=info,errors=bad))
    for start in (1,15):
        f=OUT/f'Videos{start:02}.zip'
        with zipfile.ZipFile(f.with_suffix('.part'),'w',zipfile.ZIP_DEFLATED) as z:
            z.write(OUT/'clips.json','clips.json')
            for r in info:
                j=r['index']
                if start<=j<start+14:z.write(OUT/('clip%02d'%j)/'silent.mp4',f'{j:02}.mp4')
        f.with_suffix('.part').replace(f);print('READY',f.name)
if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    if 'photos' in sys.argv:photos()
    if 'videos' in sys.argv:videos()
