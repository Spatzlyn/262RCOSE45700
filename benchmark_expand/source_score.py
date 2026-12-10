"""Source-object evaluation only. Predictions: one JSONL row per image, item_id and objects [{category,box}]."""
import argparse
from collections import Counter,defaultdict
from .build import Path,rows,read,dump,sha
from backend.scorer.score import match_boxes
from backend.scorer.v11.instances import valid_box

def score(base,predictions):
    if sha(base/'selected.jsonl')!=read(base/'stats.json')['source_index_sha256']:raise ValueError('Changed index')
    ids={i['item_id'] for i in rows(base/'selected.jsonl')}
    preds=rows(predictions);by={p['item_id']:p['objects'] for p in preds}
    if len(by)!=len(preds) or not set(by)<=ids:raise ValueError('Duplicate or unknown item')
    c=defaultdict(Counter);excluded=0
    for i in ids:
        gt=read(base/'source'/(i+'.json'))['objects']
        if any(o['crowd'] for o in gt):excluded+=1;continue
        def clean(o,j):
            if not valid_box(o['box']) or not isinstance(o['category'],str):raise ValueError(i)
            return {'object_id':str(j),'class':o['category'],'bbox_xyxy_norm':o['box']}
        g=[clean(o,j) for j,o in enumerate(gt)]
        p=[clean(o,j) for j,o in enumerate(by.get(i,[]))]
        for o in g:c[o['class']]['gt']+=1
        for o in p:c[o['class']]['pred']+=1
        for m in match_boxes(p,g,.5,kind_key='class')['pairs']:c[g[int(m['reference_id'])]['class']]['tp']+=1
    for v in c.values():
        v['fn']=v['gt']-v['tp'];v['fp']=v['pred']-v['tp']
        v['recall']=v['tp']/v['gt'] if v['gt'] else None
        v['precision']=v['tp']/v['pred'] if v['pred'] else None
        v.setdefault('tp',0);v.setdefault('gt',0);v.setdefault('pred',0)
    return dict(scope='source objects only',images=len(ids)-excluded,excluded_crowd_scenes=excluded,
                missing_requests=len(ids-set(by)),by_category=c)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base',type=Path);p.add_argument('predictions',type=Path)
    a=p.parse_args();print(dump(score(a.base,a.predictions)))
