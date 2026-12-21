"""Recompute aggregate handoff from the three validation archives. No AWS writes."""
import csv, hashlib, json, sys, zipfile
from pathlib import Path
from collections import Counter,defaultdict
from statistics import mean
from benchmark_expand.validation.verify_dev import inspect,unwrap,box,decode,iou
from benchmark_expand.reliability import estimate

if not __debug__: raise RuntimeError('Run without -O')
root=Path(sys.argv[1])
files={k:root/(k+'_results.zip') for k in ['newphotos','scorephotos','newvideos']}
def digest(b):return hashlib.sha256(b).hexdigest()
p,s,v=[zipfile.ZipFile(f) for f in files.values()]
for z in [p,s,v]:
    assert not z.testzip() and len(set(z.namelist()))==len(z.namelist())
for f in p.namelist(): assert p.read(f)==s.read(f),f
def j(z,f):return json.loads(z.read(f))
def csvrows(z,f):return list(csv.DictReader(z.read(f).decode('utf-8-sig').splitlines()))
assert digest(s.read('approved120.json'))==j(s,'review_lock.json')['sha']
assert digest(v.read('approved_video.json'))==j(v,'new_video/lock.json')['review']
allgt=j(s,'approved120.json')['answers']
gt={i:t for i,t in allgt.items() if t['decision']=='keep'}
sel=list(csv.DictReader(Path(__file__).with_name('selection120.csv').read_text(encoding='utf-8-sig').splitlines()))
assert set(allgt)=={x['item_id'] for x in sel} and len({x['recording'] for x in sel})==len(sel)==120 and len(gt)==104
rels=['R1','R2','R3']
out={'sha256':{k:digest(f.read_bytes()) for k,f in files.items()},'photos':{'n':104,'held':16,'relations':312,'truth':{k:Counter(x[k] for x in gt.values()) for k in rels},'runs':{}},'transfer':{}}
always=[sum(t[k]=='P' for k in rels)/3 for t in gt.values()]
def diff(a,b):return estimate(x-y for x,y in zip(a,b))
scores={}
out['scope']='diagnostic_only'
out['normalize_before_retry']={}
out['models']={}
pool_ids={r['item_id'] for r in csv.DictReader(Path(__file__).with_name('selection120.csv').read_text(encoding='utf-8-sig').splitlines())}
assert pool_ids==set(allgt)
for m in 'ab':
    d='photo_runs/new120/'+m+'/'
    proto=j(p,d+'revised/protocol.json')
    out['models'][m]=proto['model']['model_id']
    assert set(proto['items'])==set(allgt)==set(j(p,d+'baseline/protocol.json')['items'])
    assert proto['prompt']==j(p,'photo_runs/new120/a/revised/protocol.json')['prompt']
    replay=Counter()
    for i,t in gt.items():
        stem=d+'revised/'+i
        for n in [1,2]:
            a=j(p,stem+'.'+str(n)+'.json')
            ok,pred,_=inspect(dict(a,output_text=unwrap(a['output_text'])))
            if ok:break
        replay['second_calls']+=int(n==2)
        replay['valid']+=ok
        replay['strict_hits']+=ok*sum(pred.get(k)==t[k] for k in rels)
    out['normalize_before_retry'][m]=replay
    details=csvrows(s,d+'details.csv')
    idx={(x['arm'],x['item'],x['relation']):x for x in details}
    assert len(idx)==len(details)==936
    summary={x['arm']:x for x in csvrows(s,d+'summary.csv')}
    for version in ['baseline','revised']:
        assert all(d+version+'/'+i+'.1.json' in p.namelist() for i in allgt)
    for arm in ['baseline','revised','retry']:
        stat=Counter();cm={k:Counter() for k in rels};acc=[]
        for i,t in gt.items():
            stem=d+('baseline' if arm=='baseline' else 'revised')+'/'+i
            a=j(p,stem+'.1.json')
            if arm=='retry' and not inspect(a)[0]:a=j(p,stem+'.2.json')
            ok,pred,_=inspect(a)
            text=unwrap(a.get('output_text',''))
            valid,norm,_=inspect(dict(a,output_text=text))
            hits=0
            for k in rels:
                b=pred.get(k,'missing');row=idx[arm,i,k]
                assert (row['truth'],row['prediction'],row['valid'])==(t[k],b,str(ok))
                assert norm.get(k,'missing')==b
                cm[k][t[k]+'>'+b]+=1
                hits+=b==t[k]
                stat[k]+=b==t[k]
            acc.append(hits/3)
            stat.update(dict(raw_valid=int(ok),normalized_valid=int(valid),hits=hits,strict=hits*ok,normalized_strict=hits*valid,example_coordinate=int(valid and any(x['box']==[.2,.3,.4,.7] for x in json.loads(text)['objects']))))
        q=summary[arm]
        assert (stat['raw_valid'],stat['strict'],round(mean(acc),5))==(int(q['format_pass']),int(q['strict_hits']),float(q['mean']))
        scores[m,arm]=acc
        out['photos']['runs'][m+'_'+arm]=dict(stat,confusion=cm,balanced=float(q['balanced']),accuracy=estimate(acc),vs_always_P=diff(acc,always),vs_baseline=diff(acc,scores[m,'baseline']))
out['photos']['always_P_hits']=round(sum(always)*3)
out['photos']['A_minus_B_revised']=diff(scores['a','revised'],scores['b','revised'])
ins={x['item_id']:x for x in j(v,'new_video/input_all.json')['items']}
refs={x['item_id']:x for x in j(v,'new_video/refs.json')}
assert set(ins)==set(refs) and len(ins)==12
d='video_runs/new_video/'
assert digest(v.read('new_video/input_all.json'))==j(v,d+'protocol.json')['input']
for f in v.namelist():
    if f.startswith(d) and f.endswith('.json') and not f.endswith('protocol.json'):
        a=j(v,f)['audit'];i=a['item_id'];t=ins[i]
        assert max(a['frame_indices'])==t['decision_frame_index']
        assert max(a['frame_times'])<=t['decision_time_s']+1e-5
        assert 0<refs[i]['event_time_s']-t['decision_time_s']<=2.000001
        assert t['clip_id'] in j(v,'approved_video.json')['clips']
        label=j(v,'approved_video.json')['clips'][t['clip_id']]
        assert label['decision']=='keep' and [label['targets'][str(t['decision_frame_index']+1)]]==refs[i]['target_candidate_ids']
        assert refs[i]['target_box_xyxy_px']==next(c['bbox_xyxy_px'] for c in t['candidates'] if c['candidate_id'] in refs[i]['target_candidate_ids'])
tab={(int(x['attempt']),x['item']):x for x in csvrows(v,d+'details.csv')}
out['transfer'].update(n=len(ins),incidents=len(set(t['clip_id'] for t in ins.values())),multiple=sum(len(t['candidate_ids'])>1 for t in ins.values()),random=mean(1/len(t['candidate_ids']) for t in ins.values()),bottom=sum(float(tab[1,i]['bottom']) for i in ins),area=sum(float(tab[1,i]['area']) for i in ins))
for attempt in [1,2]:
    paired={}
    for arm in ['single','history']:
        stats=Counter();by=defaultdict(list);total=0
        for i,t in ins.items():
            ref=refs[i];row=tab[attempt,i]
            def raw(task):
                prefix=d+arm+'/'+i+'/'+task
                a=j(v,prefix+'1.json')['raw']
                return j(v,prefix+'2.json')['raw'] if attempt==2 and decode(a,task,t) is None else a
            sel=decode(raw('select'),'select',t) in ref['target_candidate_ids']
            text=raw('box');b,status=box(text,t);orig=decode(text,'box',t)
            assert orig is None or orig==b
            u=iou(b,ref['target_box_xyxy_px']) if b else 0
            hit=int(u>=.5);total+=u
            rawhit=int(orig is not None and hit)
            assert (int(row[arm]),int(row[arm+'_loc50']))==(int(sel),rawhit)
            by[t['clip_id']].append(hit)
            stats[status]+=1
            stats.update(dict(selected=int(sel),raw_valid=int(orig is not None),raw_hit=rawhit,normalized_hit=hit,joint=hit*sel,multiple_hit=hit*(len(t['candidate_ids'])>1)))
        paired[arm]=[mean(by[k]) for k in sorted(by)]
        out['transfer'][arm+str(attempt)]=dict(stats,mean_iou=total/len(ins),incident_location=estimate(paired[arm]))
    out['transfer']['history_minus_single'+str(attempt)]=diff(paired['history'],paired['single'])
print(json.dumps(out,indent=2))
