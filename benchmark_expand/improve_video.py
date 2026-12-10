"""Do not expose contact labels to generation. Separate supplied-candidate selection from free localization."""
from .expand_validation import *
from .reliability import video,parsed,estimate,iou
from .recover99 import unique
from statistics import mean
R=F/'track2_expansion/reviewed20'
CK=Path('/data/models/gemma-4-E4B-it')
COMMON='전방 카메라의 시간순 관측이다. 마지막 사진까지 보이는 위치, 차량 진행 방향, 보행자의 진행 가능 경로를 비교한다. 여러 장이면 상대 이동도 고려한다. 향후 2초 내 자차와 접촉할 가능성이 가장 높은 보행자 한 명을 선택한다. 화면에서 가장 크거나 아래에 있다는 이유만으로 고르지 않는다. 설명이나 Markdown 없이 JSON 하나만 출력한다. '
BOX=COMMON+'선택한 사람의 마지막 사진 속 현재 보이는 전신 경계를 {"box_2d":[위,왼쪽,아래,오른쪽]}으로 출력한다. 각 축을 0~1000 정수로 정규화한다. 위와 아래는 세로, 왼쪽과 오른쪽은 가로다.'
def convert(v,w,h,yfirst=True):
    if not isinstance(v,list) or len(v)!=4 or not all(type(x) in (int,float) and 0<=x<=1000 for x in v):return None
    y,x,b,r=v if yfirst else [v[1],v[0],v[3],v[2]]
    if x>=r or y>=b:return None
    return [x*w/1000,y*h/1000,r*w/1000,b*h/1000]
def decode(s,task,t):
    try:o=json.loads(s,object_pairs_hook=unique)
    except ValueError:return None
    if not isinstance(o,dict):return None
    if task=='select':
        v=o.get('target_id')
        return v if set(o)=={'target_id'} and type(v)==int and v in t['candidate_ids'] else None
    v=o.get('box_2d')
    if set(o)!={'box_2d'} or not isinstance(v,list) or not all(type(x)==int for x in v):return None
    return convert(v,t['width'],t['height'])
def prepare():
    d=read(OUT/'approved_video.json');meta=read(OUT/'clips.json')
    if not d.get('reviewer') or set(d['clips'])!={x['clip'] for x in meta['items']}:raise ValueError('review coverage')
    root=OUT/'new_video';root.mkdir(exist_ok=True)
    items=[];refs=[];seen=set()
    for c in meta['items']:
        name=c['clip'];v=d['clips'][name]
        if v['decision'] in ('hold','exclude') and v.get('reason'):continue
        if v['decision']!='keep' or v['domain'] not in ('local','transfer') or c['group'] in seen:raise ValueError(name)
        seen.add(c['group']);e=v['contact'];ts=c['times']
        if type(e)!=int or not 1<=e<=len(ts) or sha(V/c['path'])!=c['sha']:raise ValueError(name)
        valid={str(k) for k in map(int,c['boxes']) if 0<ts[e-1]-ts[k-1]<=2.0000001 and c['boxes'][str(k)]}
        if set(v['targets'])!=valid:raise ValueError(('review every eligible frame',name,valid))
        for k,x in v['targets'].items():
            if isinstance(x,str) and x.strip():continue # documented reason for omission
            cs=[dict(candidate_id=j,bbox_xyxy_px=b,source='aihub_frame_label') for j,b in enumerate(c['boxes'][k],1)]
            if type(x)!=int or not 1<=x<=len(cs):raise ValueError((name,k))
            i=f"v{c['index']:02}_f{int(k):03}"
            items.append(dict(item_id=i,clip_id=name,video_relpath=c['path'],decision_time_s=ts[int(k)-1],decision_frame_index=int(k)-1,candidates=cs,candidate_ids=list(range(1,len(cs)+1)),width=c['size'][0],height=c['size'][1]))
            refs.append(dict(item_id=i,domain=v['domain'],event_time_s=ts[e-1],target_candidate_ids=[x],target_box_xyxy_px=cs[x-1]['bbox_xyxy_px']))
    if not items:raise ValueError('no eligible frames')
    freeze(root/'lock.json',dict(review=sha(OUT/'approved_video.json'),inventory=sha(OUT/'clips.json')))
    freeze(root/'input_all.json',dict(items=items));freeze(root/'refs.json',refs)
def run(root):
    from ai_model.track2 import run_track2_v2 as v2
    dest=OUT/'video_runs'/root.name;dest.mkdir(parents=True,exist_ok=True)
    path=root/'input_all.json'
    freeze(dest/'protocol.json',dict(input=sha(path),script=sha(Path(__file__)),runner=sha(Path(v2.__file__)),config=sha(CK/'config.json'),box=BOX))
    loaded=None
    for t in read(path)['items']:
        i=t['item_id']
        for arm in ['single','history']:
            seq,marked,q,record=v2.prepare_item(t,V,arm)
            if record['decoded_last_frame_index']!=t['decision_frame_index'] or max(record['frame_times'])>t['decision_time_s']+.00001:raise ValueError(i)
            for task,prompt,last in [('select',COMMON+'마지막 화면의 후보 '+str(t['candidate_ids'])+' 중 하나를 {"target_id":정수} 형식으로 답한다.',marked),('box',BOX,seq[-1][2])]:
                for attempt in [1,2]:
                    f=dest/arm/i/f'{task}{attempt}.json';f.parent.mkdir(parents=True,exist_ok=True)
                    prompt_now=prompt+(' 직전 응답이 규격을 위반했다. 키와 숫자 범위를 확인한다.' if attempt==2 else '')
                    if not f.exists():
                        print(i,arm,task,attempt,flush=True)
                        if loaded is None:loaded=v2.load_model(CK)
                        raw=v2.infer(*loaded,[x[2] for x in seq[:-1]]+[last],prompt_now)
                        audit={k:record[k] for k in ('item_id','frame_indices','frame_times','video_sha256')}
                        tmp=f.with_suffix('.tmp');write(tmp,dict(raw=raw,prompt=prompt_now,audit=audit));tmp.replace(f)
                    if decode(read(f)['raw'],task,t) is not None:break
def score(root):
    dest=OUT/'video_runs'/root.name
    refs={r['item_id']:r for r in (rows(root/'store/track2/references.jsonl') if root==R else read(root/'refs.json'))}
    table=[]
    for t in read(root/'input_all.json')['items']:
        i=t['item_id'];r=refs[i];target,=r['target_candidate_ids'];cs=t['candidates'];truth=r['target_box_xyxy_px']
        def base(fn):
            z=[fn(c['bbox_xyxy_px']) for c in cs]
            return sum(x==max(z) and c['candidate_id']==target for x,c in zip(z,cs))/z.count(max(z))
        for attempt in (1,2):
            row=dict(domain=r.get('domain','development'),attempt=attempt,clip=t['clip_id'],item=i,people=len(cs),seconds=r['event_time_s']-t['decision_time_s'],random=1/len(cs),bottom=base(lambda b:b[3]),area=base(lambda b:(b[2]-b[0])*(b[3]-b[1])))
            for arm in ('single','history'):
                def val(task):
                    def get(k):return decode(read(dest/arm/i/f'{task}{k}.json')['raw'],task,t)
                    x=get(1)
                    return get(2) if x is None and attempt==2 else x
                choice=val('select');box=val('box');u=iou(box,truth) if box else 0
                row.update({arm:int(choice==target),arm+'_selection_valid':int(choice is not None),arm+'_box_valid':int(box is not None),arm+'_iou':u,arm+'_loc50':int(u>=.5)})
            row['history_minus_single']=row['history']-row['single']
            row['history_minus_bottom']=row['history']-row['bottom']
            table.append(row)
    csvout(dest/'details.csv',table);tab=[]
    for dom in sorted({r['domain'] for r in table}):
        for attempt in (1,2):
            ls=[r for r in table if r['domain']==dom and r['attempt']==attempt]
            for label,sub in [('all',ls),('multiple',[r for r in ls if r['people']>1]),('bottom_not_perfect',[r for r in ls if r['bottom']<1])]+[(str(k/2)+'s_lower',[r for r in ls if k/2<round(r['seconds'],5)<=(k+1)/2]) for k in range(4)]:
                if not sub:continue
                for metric in list(sub[0])[6:]:
                    groups={}
                    for r in sub:groups.setdefault(r['clip'],[]).append(r[metric])
                    tab.append(dict(domain=dom,attempt=attempt,subset=label,metric=metric,frames=len(sub),frame_mean=mean(x[metric] for x in sub),**estimate(mean(v) for v in groups.values())))
    csvout(dest/'summary.csv',tab)
if __name__=='__main__':
    root=R
    if sys.argv[1]=='new':prepare();root=OUT/'new_video'
    run(root);score(root)
