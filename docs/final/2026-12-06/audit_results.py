"""Run with PYTHONPATH pointing to the team checkout, cwd the extracted private results.
No edits to predictions or official scores. Prints aggregate diagnostics only."""
import json,re
from pathlib import Path
from collections import Counter
from statistics import mean
from backend.scorer.score import check_format,load_schema,match_boxes
from backend.scorer.v11.instances import _entries,valid_box,category,size_group
read=lambda p:json.loads(Path(p).read_text())
def unwrap(s):
    return re.sub(r'^```json\s*|\s*```$','',s.strip())
refs=[json.loads(l)['reference'] for l in Path('consensus_proposal.jsonl').read_text().splitlines()]
schema=load_schema('1.1-review')
out={}
for k in 'ab':
    c=Counter();out[k]={};err=Counter()
    for r in refs:
        i=r['item_id'];p=read(f'model/kakao_diag_{k}/predictions/{i}.json')
        assert p['input_sha256']==next(x['image_sha256'] for x in read('diagnostic_input.json')['items'] if x['item_id']==i)
        c['strict']+=check_format(i,p,schema)['valid']
        f=check_format(i,dict(p,output_text=unwrap(p['output_text'])),schema)
        c['unwrapped_valid']+=f['valid']
        err.update(f['errors'])
        if not f['parsed']:continue
        t=f['parsed']['track1'];c['parsed']+=1
        states=[]
        for rel in ('R1','R2','R3'):
            a=r['relations'][rel]['state'];b=t['relations'][rel]['state']
            c[rel]+=a==b;c[rel+' '+a+'->'+b]+=1;states.append((a,b))
        out[k][i]=states
        gt,_=_entries(r,'R1');pred,_=_entries(t,'R1')
        pred=[e for e in pred if valid_box(e.get('bbox_xyxy_norm'))]
        matches=match_boxes(pred,gt,.5,kind_key='class')['pairs']
        hits={m['reference_id'] for m in matches}
        c['pred']+=len(pred)
        for g in gt:
            for name in (category(g,'R1'),size_group(g)):
                c[name]+=1;c[name+'_hit']+=g['object_id'] in hits
    print(k,c,err.most_common(4))
both=set(out['a'])&set(out['b'])
for k in 'ab':
    print('paired',k,[sum(out[k][i][j][0]==out[k][i][j][1] for i in both) for j in range(3)])
print('paired always P',sum(a=='P' for i in both for a,b in out['a'][i]))
def iou(a,b):
    x,y,u,v=a;w,h,s,t=b
    z=max(0,min(u,s)-max(x,w))*max(0,min(v,t)-max(y,h))
    return z/((u-x)*(v-y)+(s-w)*(t-h)-z)
R=Path('track2_expansion/reviewed20')
gt={r['item_id']:r for r in map(json.loads,(R/'store/track2/references.jsonl').read_text().splitlines())}
for split in ('run','single','history'):
    results=[]
    for it in read(R/'input_all.json')['items']:
        i=it['item_id'];d=R/split/i;g=gt[i]['target_box_xyxy_px'];w,h=it['width'],it['height']
        boxes={e['candidate_id']:e['bbox_xyxy_px'] for e in it['candidates']}
        ok=read(d/'select_validation.json')['valid']
        sel=read(d/'select_raw.txt')['target_id'] if ok else None
        boxok=read(d/'box_validation.json')['valid']
        x,y,u,v=json.loads(unwrap((d/'box_raw.txt').read_text()))['bbox_xyxy']
        scores=[iou(b,g) for b in ([x,y,u,v],[y,x,v,u],[x*w/1000,y*h/1000,u*w/1000,v*h/1000],[y*w/1000,x*h/1000,v*w/1000,u*h/1000])]
        results.append([scores[0] if boxok else 0,*scores,iou(boxes[sel],g) if ok else 0])
    print(split,[(round(mean(a),5),sum(x>=.5 for x in a)) for a in zip(*results)])
for k in 'ab':
    grouped=Counter()
    for r in refs:
        i=r['item_id']
        if i not in both:continue
        p=read(f'model/kakao_diag_{k}/predictions/{i}.json')
        t=json.loads(unwrap(p['output_text']))['track1']
        gs,_=_entries(r,'R1');ps,_=_entries(t,'R1')
        pairs=match_boxes([e for e in ps if valid_box(e.get('bbox_xyxy_norm'))],gs,.5,kind_key='class')['pairs']
        hits={m['reference_id'] for m in pairs}
        for g in gs:
            grouped[(category(g,'R1'),size_group(g),g['object_id'] in hits)]+=1
    print('paired objects',k,grouped)
E=R.parent/'early7'
for d,items,truth in [(E,read(E/'input.json')['items'],{r['item_id']:r for r in map(json.loads,(E/'draft.jsonl').read_text().splitlines())}),(R,read(R/'input_all.json')['items'],gt)]:
    rules={'bottom':lambda b,w:b[3],'area':lambda b,w:(b[2]-b[0])*(b[3]-b[1]),'center':lambda b,w:-abs(b[0]+b[2]-w)}
    for name,fn in rules.items():
        correct=[]
        for it in items:
            j=max(it['candidates'],key=lambda e:fn(e['bbox_xyxy_px'],it['width']))['candidate_id']
            correct.append(j in truth[it['item_id']]['target_candidate_ids'])
        print(d.name,name,sum(correct),len(items))
    for arm in ('single','history'):
        answers={row['item']:row[arm] for row in read(d/'comparison.json')['items']}
        prefix='early-' if d==E else ''
        for i,j in answers.items():
            assert read(d/(prefix+arm)/i/'select_raw.txt')['target_id']==j
        print(d.name,arm,sum(j in truth[i]['target_candidate_ids'] for i,j in answers.items()))
