"""Optional development ablations. One generation per condition. No API writes."""
import os,sys,json
from collections import Counter
from statistics import median
from PIL import Image
from benchmark_expand import improve_photo as p, improve_video as v
from .check import validate,box,iou

OUT=p.OUT/'ablation_1210_v1'
read=p.read
save=p.model.save
plain=p.NEW.split(' 예를 들어 화면')[0]+'. box_2d와 픽셀 단위는 쓰지 않는다. 좌우와 상하의 순서를 확인하고 JSON을 닫는다.'
contact=plain+"""
R1 판정 전에 각 후보의 바퀴 또는 발이 노면과 맞닿는 지점을 확인한다. 차체나 상체가 겹쳐 보이는 것만으로 점유로 판단하지 않는다.
진행 영역 안에 접지가 확인되는 대상이 있으면 P. 확정 대상이 없고 경계나 가려진 접지 때문에 판단이 갈리면 U. 확인 가능한 진행 영역이 비어 있거나 대상이 모두 바깥이면 A.
이 판단 과정은 출력하지 않는다."""
def choose(seq,n):
    if not seq or n<2:raise ValueError('sequence')
    if len(seq)<=n:return seq
    return [seq[round(i*(len(seq)-1)/(n-1))] for i in range(n)]

def lock(f,data):
    if f.exists() and read(f)!=data:raise ValueError('Protocol changed '+str(f))
    if not f.exists():save(f,data)

def photo(m):
    root=OUT/m;old=p.OUT/'photo_runs/dev99'/m/'revised'
    meta=read(old/'protocol.json')
    if meta['prompt']!=p.NEW or p.sha(p.CK[m]/'config.json')!=meta['model']['config_sha256']:raise ValueError('model or prompt')
    parts=[p.OLDOUT/q/'sealed' for q in ('base50','contrast50')]
    ls=[x for part in parts for x in read(part/'inputs.json')['items']]
    if len(ls)!=99 or [x['item_id'] for x in ls]!=meta['items']:raise ValueError('dev99 order')
    arms={'no_example':plain,'contact':contact}
    lock(root/'protocol.json',dict(base=meta,arms=arms,retry_limit=0))
    loaded=None
    for n,x in enumerate(ls,1):
        path=p.ROOT/'images'/x['image_relpath'];i=x['item_id']
        if p.sha(path)!=x['image_sha256']:raise ValueError(i)
        for name,prompt in arms.items():
            f=root/name/(i+'.json')
            if f.exists():continue
            if loaded is None:loaded=p.model.load_model(p.CK[m],meta['model']['quantization'])
            proc,net,cfg=loaded;p.model.PROMPT=prompt
            with Image.open(path) as im:a=p.model.generate(proc,net,cfg['model_type']=='gemma4',[im.convert('RGB')],meta['settings'])
            save(f,dict(a,item_id=i,input_sha256=x['image_sha256']))
            print(m,name,n,99,flush=True)
    truth={i:t for part in parts for i,t in read(part/'states.json')['states'].items()}
    result={}
    for name in ['revised',*arms]:
        c=Counter();coords=Counter()
        for x in ls:
            i=x['item_id'];a=read(old/(i+'.1.json') if name=='revised' else root/name/(i+'.json'))
            if a['input_sha256']!=x['image_sha256']:raise ValueError(i)
            q=validate(a);t=truth[i];s=q['states']
            hits=sum(t[k]==s.get(k) for k in p.model.REL)
            c.update(dict(n=1,raw_valid=int(p.inspect(a)[0]),valid=int(q['valid']),hits=hits,strict_hits=hits*q['valid'],example=int(q['example_box'])))
            c['R1_'+t['R1']+'_to_'+s.get('R1','missing')]+=1
            if q['valid']:coords.update(tuple(o['box']) for o in q['parsed']['objects'])
        result[name]=dict(c,unique_boxes=len(coords),top_box_count=max(coords.values(),default=0))
    save(root/'summary.json',result);print(result)

def video():
    from ai_model.track2 import run_track2_v2 as model
    root=OUT/'video';old=p.OUT/'video_runs/reviewed20'
    ls=read(v.R/'input_all.json')['items']
    meta=read(old/'protocol.json')
    if len(ls)!=20 or meta['box']!=v.BOX or meta['config']!=p.sha(v.CK/'config.json') or meta['input']!=p.sha(v.R/'input_all.json'):raise ValueError('dev20 mismatch')
    lock(root/'protocol.json',dict(base=meta,frames=[3,5],sampling='uniform over available history including last',retry_limit=0))
    loaded=None
    for n,t in enumerate(ls,1):
        i=t['item_id'];seq,_,_,rec=model.prepare_item(t,v.V,'history')
        prev=read(old/'history'/i/'box1.json')
        if (prev['prompt']!=v.BOX or prev['audit']['video_sha256']!=rec['video_sha256'] or prev['audit']['frame_indices']!=rec['frame_indices'] or seq[-1][0]!=t['decision_frame_index'] or max(z[1] for z in seq)>t['decision_time_s']+1e-5):raise ValueError(i)
        for k in [3,5]:
            f=root/str(k)/i/'box1.json'
            if f.exists():continue
            sub=choose(seq,k)
            if loaded is None:loaded=model.load_model(v.CK)
            raw=model.infer(*loaded,[x[2] for x in sub],v.BOX)
            save(f,dict(raw=raw,prompt=v.BOX,item_id=i,frames=[x[0] for x in sub],times=[x[1] for x in sub]))
            print('video',k,n,20,flush=True)
    refs={r['item_id']:r for r in v.rows(v.R/'store/track2/references.jsonl')}
    result={}
    for arm in ['single','3','5','history']:
        c=Counter();ratios=[]
        for t in ls:
            i=t['item_id'];r=refs[i]['target_box_xyxy_px']
            a=read((root if arm.isdigit() else old)/arm/i/'box1.json')
            b,status=box(a['raw'],t);c[status]+=1;c['n']+=1
            if b:
                c['center_in_gt']+=int(r[0]<=(b[0]+b[2])/2<=r[2] and r[1]<=(b[1]+b[3])/2<=r[3])
                c['iou50']+=int(iou(b,r)>=.5)
                ratios.append((b[2]-b[0])*(b[3]-b[1])/((r[2]-r[0])*(r[3]-r[1])))
        result[arm]=dict(c,iou50=c['iou50'],center_in_gt=c['center_in_gt'],median_area_ratio=median(ratios) if ratios else None)
    save(root/'summary.json',result);print(result)

if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:]==['video']:video()
    elif sys.argv[1:] in [['a'],['b']]:photo(sys.argv[1])
    else:raise SystemExit('choose video, a or b')
