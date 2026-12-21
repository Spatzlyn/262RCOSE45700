"""CPU audit of extracted dev_results. No model calls or changes to stored runs."""
from pathlib import Path
from collections import Counter
import csv, json, re, sys
from benchmark_expand.improve_photo import inspect
from benchmark_expand.improve_video import decode, iou
from benchmark_expand.recover99 import unique

def read(p):return json.loads(p.read_text())
def unwrap(s):
    m=re.fullmatch(r'\s*```(?:json)?\s*(.*?)\s*```\s*',s,re.S|re.I)
    return m[1] if m else s
def box(text,t):
    try:v=json.loads(unwrap(text),object_pairs_hook=unique)
    except ValueError:return None,'bad_json'
    if isinstance(v,list):
        if len(v)!=1:return None,'empty' if not v else 'multiple'
        v=v[0]
    if not isinstance(v,dict) or set(v)-{'box_2d','label'}:return None,'other'
    b=decode(json.dumps({'box_2d':v.get('box_2d')}),'box',t)
    return b,'valid' if b else 'bad_box'
def main(root,gt):
    for k in 'ab':
        d=root/'photo_runs/dev99'/k
        rows=list(csv.DictReader((d/'details.csv').open(encoding='utf-8-sig')))
        for arm in ['baseline','revised','retry']:
            rs=[r for r in rows if r['arm']==arm]
            assert len(set((r['item'],r['relation']) for r in rs))==len(rs)==297
            cnt=Counter(r['relation'] for r in rs if r['truth']==r['prediction'])
            cnt['strict']=sum(r['valid']=='True' and r['truth']==r['prediction'] for r in rs)
            cnt['always_P']=sum(r['truth']=='P' for r in rs)
            cnt['pred_P']=sum(r['prediction']=='P' for r in rs)
            cnt['valid']=sum(r['valid']=='True' for r in rs if r['relation']=='R1')
            if arm!='baseline':
                for item in {r['item'] for r in rs}:
                    a=read(d/'revised'/(item+'.1.json'))
                    if arm=='retry' and not inspect(a)[0]:a=read(d/'revised'/(item+'.2.json'))
                    s=unwrap(a['output_text'])
                    ok,p,_=inspect(dict(a,output_text=s))
                    cnt['unwrapped']+=ok
                    for r in rs:
                        if item==r['item']:assert p.get(r['relation'],'missing')==r['prediction']
                    if ok:cnt['example_box']+=any(o['box']==[.2,.3,.4,.7] for o in json.loads(s)['objects'])
            print(k,arm,dict(cnt))
    d=root/'video_runs/reviewed20'
    refs={r['item_id']:r for r in map(json.loads,(gt/'store/track2/references.jsonl').read_text().splitlines())}
    ins={t['item_id']:t for t in read(gt/'input_all.json')['items']}
    assert len(refs)==20 and set(refs)==set(ins)
    for arm in ['single','history']:
        for attempt in [1,2]:
            c=Counter();total=0
            for i,t in ins.items():
                z=d/arm/i
                def raw(task):
                    s=read(z/(task+'1.json'))['raw']
                    if attempt==2 and decode(s,task,t) is None:s=read(z/(task+'2.json'))['raw']
                    return s
                choice=decode(raw('select'),'select',t)
                c['select']+=choice in refs[i]['target_candidate_ids']
                s=raw('box');b,status=box(s,t);c[status]+=1
                original=decode(s,'box',t)
                assert original is None or original==b
                u=iou(b,refs[i]['target_box_xyxy_px']) if b else 0
                c['raw_hit']+=int(original is not None and u>=.5)
                c['normalized_hit']+=int(u>=.5);total+=u
                c['joint']+=int(u>=.5 and choice in refs[i]['target_candidate_ids'])
                if len(t['candidate_ids'])>1:c['multi_hit']+=int(u>=.5)
            print(arm,attempt,dict(c),'mean IoU',round(total/20,5))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
