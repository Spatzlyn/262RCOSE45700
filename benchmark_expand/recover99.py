"""Post-hoc response adapter. Run from repo root with python -m benchmark_expand.recover99 extracted_results new_output."""
import re,json,sys,csv,hashlib
from pathlib import Path
from collections import Counter,defaultdict
from ai_model.track1.followup import interpret,valid_box
from .attention import match
from .build import read,csvout
MODES=['raw','wrapper','explicit','experimental']
R=('R1','R2','R3')
def unique(items):
    o=dict(items)
    if len(o)!=len(items):raise ValueError('duplicate key')
    return o
def adapt(raw,mode):
    # No references, model name, item IDs, or ground truth used in conversion.
    text=raw.get('output_text') or ''
    if mode=='raw':return raw,[]
    log=[]
    m=re.fullmatch(r'\s*```(?:json)?\s*(.*?)\s*```\s*',text,re.S|re.I)
    if m:text=m[1];log.append('unwrap')
    try:o=json.loads(text,object_pairs_hook=unique)
    except ValueError:return dict(raw,status='unparseable',output_text=''),['unparseable']
    if not isinstance(o,dict):return dict(raw,status='unparseable',output_text=''),['unparseable']
    for k in ('description','info'):
        if k in o:del o[k];log.append('omit_'+k)
    for obj in o.get('objects',[]) if isinstance(o.get('objects'),list) else []:
        if not isinstance(obj,dict):continue
        key='box_2d' if 'box_2d' in obj and 'box' not in obj else 'box'
        if mode=='experimental' and obj.get('class')=='person':
            obj['class']='pedestrian';log.append('alias_person')
        if not (mode=='experimental' or (mode=='explicit' and key=='box_2d')):continue
        v=obj.get(key)
        if isinstance(v,list) and len(v)==4 and all(type(t)==int and 0<=t<=1000 for t in v) and max(v)>1:
            y,x,b,r=v
            w=[x/1000,y/1000,r/1000,b/1000]
            if valid_box(w):
                del obj[key];obj['box']=w;log.append('assume_yxyx1000_'+key)
    return dict(raw,output_text=json.dumps(o,ensure_ascii=False)),sorted(set(log))
def main(root,out):
    out.mkdir(parents=True,exist_ok=False)
    human=read(root/'human.json')['answers']
    rows=[];att=[];groups=defaultdict(Counter);hashes={}
    for part,num in [('base50',49),('contrast50',50)]:
        d=root/part/'sealed'
        gt=read(d/'states.json')['states']
        original=read(d/'scores.json')['runs']
        inputs=read(d/'inputs.json')['items']
        assert len(inputs)==len(gt)==num
        for v in inputs:
            i=v['item_id'];truth=gt[i];note=human[i].get('attention')
            assert human[i]['decision']=='keep' and all(human[i][k]==truth[k] for k in R)
            for model in 'ab':
                for arm in ['compact','zoom']:
                    f=d/'runs'/model/arm/(i+'.json');raw=read(f)
                    hashes[str(f.relative_to(root))]=hashlib.sha256(f.read_bytes()).hexdigest()
                    assert raw['input_sha256']==v['image_sha256'] and raw['item_id']==i
                    for mode in MODES:
                        p,actions=adapt(raw,mode)
                        ok,state,pred,err=interpret(i,p,False)
                        if mode=='raw':initial=state
                        assert initial==state
                        hit=sum(state.get(k)==truth[k] for k in R)
                        key=dict(part=part,model=model,arm=arm,mode=mode)
                        for group in [part,'combined']:
                            c=groups[group,model,arm,mode]
                            c.update(n=1,valid=int(ok),readable=int(len(state)==3),state_hits=hit,strict_hits=hit*int(ok),denominator=3)
                            for k in R:c[k]+=int(state.get(k)==truth[k])
                        rows.append(dict(**key,item=i,valid=ok,actions=' '.join(actions),errors=' '.join(sorted(set(err))),expected=''.join(truth[k] for k in R),predicted=''.join(state.get(k,'?') for k in R),hits=hit))
                        if mode!='raw' and ok:
                            dest=out/'accepted'/mode/part/model/arm/(i+'.json')
                            dest.parent.mkdir(parents=True,exist_ok=True)
                            dest.write_text(p['output_text']+'\n',encoding='utf8')
                        if note:
                            pairs=match(note['objects'],pred) if ok else {}
                            # Preserve exact labels and separately measure location and common vehicle category.
                            def coarse(k):return 'truck_bus' if k in ('truck','bus','truck_bus') else k
                            def rematch(fn):
                                return match([dict(o,category=fn(o['category'])) for o in note['objects']],
                                             [dict(o,**{'class':fn(o['class'])}) for o in pred]) if ok else {}
                            common=rematch(coarse);location=rematch(lambda k:'any')
                            for j,t in enumerate(note['objects']):
                                att.append(dict(**key,item=i,target=t['id'],label=t['description'],source_class=t['category'],common_iou=common.get(j,('',''))[1],location_iou=location.get(j,('',''))[1],location_class=pred[int(location[j][0])]['class'] if j in location else '',status='invalid' if not ok else 'listed' if j in pairs else 'not_listed',iou=pairs.get(j,('',''))[1]))
        for m in 'ab':
            for a in ['compact','zoom']:
                c=groups[part,m,a,'raw'];o=original[m+'_'+a]
                assert [c[x] for x in ('valid','state_hits','strict_hits')]==[o.get(x,0) for x in ('format_pass','state_correct','strict_correct')]
    assert len(hashes)==396 and len(att)==144
    csvout(out/'summary.csv',[dict(part=g,model=m,arm=a,mode=t,**c,pass_pct=round(100*c['valid']/c['n'],2),strict_pct=round(100*c['strict_hits']/c['denominator'],2),relation_pct=round(100*c['state_hits']/c['denominator'],2)) for (g,m,a,t),c in groups.items()])
    csvout(out/'audit.csv',rows);csvout(out/'attention.csv',att)
    csvout(out/'unresolved.csv',[r for r in rows if r['mode']=='experimental' and not r['valid']])
    (out/'raw_sha256.json').write_text(json.dumps(hashes,indent=2))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
