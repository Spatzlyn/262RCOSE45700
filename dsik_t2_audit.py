"""Offline Track 2 response-format audit. No inference, rewriting or GT-based repairs.
Both models and all input conditions use exactly the same answer parser.
"""
import csv,hashlib,json,os,re,sys,tempfile
from collections import Counter,defaultdict
from pathlib import Path
from statistics import mean
import dsik_track2 as d

FENCE=re.compile(r'\s*' + chr(96)*3 + r'(?:json)?\s*(.*?)\s*' + chr(96)*3 + r'\s*',re.S|re.I)
WRAPPERS={'selected_pedestrian','selected_person'}
def parse(raw,task,t):
    """Recognize an unambiguous, typed value. Never search prose, reorder or rescale predictions."""
    v=d.decode(raw,task,t)
    if v is not None:return v,'original'
    if not isinstance(raw,str):return None,'invalid'
    match=FENCE.fullmatch(raw)
    try:
        obj=json.loads(match[1] if match else raw,object_pairs_hook=d.unique,
                       parse_constant=lambda _:(_ for _ in ()).throw(ValueError('constant')))
    except (ValueError,TypeError):return None,'invalid'
    if task=='select':
        if not isinstance(obj,dict) or set(obj)!={'target_id'}:return None,'invalid'
        x=d.decode(json.dumps(obj),task,t)
        return (x,'fence') if x is not None else (None,'invalid')
    if task!='box':raise ValueError(task)
    if isinstance(obj,list) and len(obj)==1:obj=obj[0]
    if not isinstance(obj,dict):return None,'invalid'
    if len(obj)==1 and set(obj)<=WRAPPERS:
        obj=next(iter(obj.values()))
        if not isinstance(obj,dict):return None,'invalid'
    if 'box_2d' not in obj or set(obj)-{'box_2d','label','selected_person','selected_pedestrian','target_id'}:
        return None,'invalid'
    # Location is a separate, unmarked image task. Extraneous IDs cannot be used as selection answers.
    if any(type(v) not in (str,int) for k,v in obj.items() if k!='box_2d'):return None,'invalid'
    x=d.decode(json.dumps({'box_2d':obj['box_2d']}),'box',t,False)
    return (x,'wrapper') if x is not None else (None,'invalid')

def summarize(rows):
    groups=defaultdict(list)
    for r in rows:groups[r['split'],r['model'],r['arm']].append(r)
    out=[]
    for (s,m,a),rs in groups.items():
        subsets=[('all',rs),('multiple',[r for r in rs if r['people']>1])]
        for i in range(4):
            subsets.append((f'({i/2},{(i+1)/2}]s',[r for r in rs if i/2<r['seconds']<=(i+1)/2]))
        for name,sub in subsets:
            if not sub:continue
            z=dict(split=s,model=m,arm=a,subset=name,n=len(sub),clips=len({r['clip'] for r in sub}))
            for k in ('select_valid','box_valid','select','loc50','joint','old_select','old_loc50','old_joint','iou','bottom','random'):
                z[k]=mean(r[k] for r in sub)
                if k not in ('iou','bottom','random'):z[k+'_n']=sum(r[k] for r in sub)
            out.append(z)
    return out

def audit(src,rows):
    output=[];counts=defaultdict(Counter);finger=hashlib.sha256()
    for split,base,t,r,h in rows:
        i=t['item_id'];target,=r['target_candidate_ids'];gt=r['target_box_xyxy_px']
        bottoms={c['candidate_id']:c['bbox_xyxy_px'][3] for c in t['candidates']}
        bottom=max(bottoms.values())
        for m in d.MODELS:
            for arm in d.ARMS:
                decoded={};old={};rules={};idx=None
                for task in ('select','box'):
                    f=src/m/i/arm/(task+'.json')
                    obj=d.read(f);meta=obj['meta'];raw=obj['raw']
                    d.require((meta['item'],meta['model'],meta['task'],meta['sha256'])==(i,m,task,h),'input mismatch '+i)
                    d.require(meta['indices'] and meta['indices']==sorted(set(meta['indices'])) and min(meta['indices'])>=0 and meta['indices'][-1]==t['decision_frame_index'],'frame mismatch')
                    d.require(idx is None or idx==meta['indices'],'unpaired prompts')
                    idx=meta['indices'];finger.update(d.sha(f).encode())
                    decoded[task],rules[task]=parse(raw,task,t)
                    old[task]=d.decode(raw,task,t)
                    d.require(old[task] is None or decoded[task]==old[task],'changed valid value')
                    counts[m][task+'_'+rules[task]]+=1
                v=decoded['select'];b=decoded['box']
                u=d.iou(b,gt);ou=d.iou(old['box'],gt)
                output.append(dict(split=split,clip=t['clip_id'],item=i,model=m,arm=arm,
                    people=len(bottoms),seconds=round(r['event_time_s']-t['decision_time_s'],5),
                    select_rule=rules['select'],box_rule=rules['box'],select_valid=int(v is not None),
                    box_valid=int(b is not None),select=int(v==target),loc50=int(u>=.5),
                    joint=int(v==target and u>=.5),iou=u,
                    old_select=int(old['select']==target),old_loc50=int(ou>=.5),
                    old_joint=int(old['select']==target and ou>=.5),
                    bottom=int(bottoms[target]==bottom)/list(bottoms.values()).count(bottom),
                    random=1/len(bottoms)))
    return output,dict(counts),finger.hexdigest()

def main():
    src=d.BASE/'paired'
    rows=d.records()
    original=d.read(src/'summary.json')
    d.require(original['times']==len(rows),'time count')
    results,counts,digest=audit(src,rows)
    d.require(len(results)*2==original['task_responses'],'missing outputs')
    stats=summarize(results)
    prev={(r['split'],r['model'],r['arm']):r for r in original['summary'] if r['subset']=='all'}
    for r in stats:
        if r['subset']!='all':continue
        old=prev[r['split'],r['model'],r['arm']]
        d.require(old['n']==r['n'] and all(abs(old[k]-r['old_'+k])<1e-8 for k in ('select','loc50','joint')),'cannot reproduce previous results')
    dest=d.BASE/'format_audit_v1'
    report=dict(response_hash=digest,script=d.sha(Path(__file__)),counts=counts,summary=stats)
    if dest.exists():
        d.require(d.read(dest/'audit.json')==report,'audit inputs changed; preserve previous report')
    else:
        with tempfile.TemporaryDirectory(dir=d.BASE) as tmp:
            folder=Path(tmp)/'ready';folder.mkdir()
            with (folder/'detail.csv').open('w',encoding='utf-8-sig',newline='') as f:
                w=csv.DictWriter(f,list(results[0]));w.writeheader();w.writerows(results)
            d.save(folder/'audit.json',report);folder.rename(dest)
    print('AUDIT',len(results)*2,'조건별 응답 | 기존 집계 재현 완료 | 모델 재실행 없음')
    for m,c in counts.items():print(m,dict(c))
    print('구분 모델 입력 | 시점수 | 읽은 대상/위치 | 대상 정답 | 위치 IoU>=0.5 | 둘 다 정답 | 평균 IoU | 여러 명 중 둘 다 정답')
    multi={(r['split'],r['model'],r['arm']):r for r in stats if r['subset']=='multiple'}
    for r in stats:
        if r['subset']!='all':continue
        key=r['split'],r['model'],r['arm'];z=multi.get(key)
        print(*key,r['n'],f"{r['select_valid_n']}/{r['box_valid_n']}",r['select_n'],r['loc50_n'],r['joint_n'],
              f"{r['iou']:.3f}",f"{z['joint_n']}/{z['n']}" if z else '-')
    print('AUDIT_DONE',dest)
if __name__=='__main__':main()