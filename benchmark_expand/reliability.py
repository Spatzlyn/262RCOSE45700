"""Paired bootstrap on independent sampling units, descriptive only."""
from .build import *
from statistics import mean
from .attention import iou
import sys

def estimate(values):
    x=list(values);r=random.Random(1210)
    if not x:return dict(n=0,mean=None,lo=None,hi=None)
    s=sorted(sum(r.choices(x,k=len(x)))/len(x) for _ in range(10000))
    return dict(n=len(x),mean=round(mean(x),5),lo=round(s[249],5),hi=round(s[9749],5))

def photos(folder):
    tab=[]
    for part in ('base50','contrast50'):
        f=folder/part/'sealed'
        gt=read(f/'states.json')
        if len(set(gt['groups'].values()))!=len(gt['states']):raise ValueError('Repeated recording')
        scores={'always_P':{i:sum(x=='P' for x in t.values())/3 for i,t in gt['states'].items()}}
        with open(f/'details.csv',encoding='utf-8-sig') as h:rr=list(csv.DictReader(h))
        for m in 'ab':
            for arm in ('compact','zoom'):
                label=m+'_'+arm
                v=defaultdict(list)
                for r in rr:
                    if r['model']==m and r['arm']==arm:v[r['item']].append(r['expected']==r['predicted'])
                assert set(v)==set(scores['always_P']) and all(len(x)==3 for x in v.values())
                scores[label]={k:mean(x) for k,x in v.items()}
                recalls=[]
                for rel in ('R1','R2','R3'):
                    by=defaultdict(list)
                    for r in rr:
                        if (r['model'],r['arm'],r['relation'])==(m,arm,rel):by[r['expected']].append(r['expected']==r['predicted'])
                    recalls.append(mean(mean(x) for x in by.values()))
                tab.append(dict(part=part,metric=label,balanced=round(mean(recalls),5),**estimate(scores[label].values())))
                for ref in ['always_P']+([m+'_compact'] if arm=='zoom' else []):
                    tab.append(dict(part=part,metric=label+' minus '+ref,balanced='',**estimate(scores[label][i]-scores[ref][i] for i in v)))
    return tab

def parsed(p):
    try:return read(p)
    except (OSError,ValueError):return {}
def video(folder):
    refs={r['item_id']:r for r in rows(folder/'store/track2/references.jsonl')}
    data=[]
    for t in read(folder/'input_all.json')['items']:
        i=t['item_id'];r=refs[i];target,=r['target_candidate_ids'];cs=t['candidates']
        delta=r['event_time_s']-t['decision_time_s']
        if not 0<delta<=2.00001 or target not in t['candidate_ids']:raise ValueError(i)
        def baseline(fn):
            v=[fn(c['bbox_xyxy_px']) for c in cs]
            return sum(x==max(v) and c['candidate_id']==target for x,c in zip(v,cs))/v.count(max(v))
        row=dict(clip=t['clip_id'],item=i,seconds=round(delta,4),people=len(cs),random=1/len(cs),bottom=baseline(lambda b:b[3]),area=baseline(lambda b:(b[2]-b[0])*(b[3]-b[1])))
        for arm in ['single','history']:
            f=folder/arm/i
            s=parsed(f/'select_raw.txt');box=parsed(f/'box_raw.txt')
            valid=parsed(f/'select_validation.json').get('valid')==True
            row[arm]=int(valid and s.get('target_id')==target)
            ok=parsed(f/'box_validation.json').get('valid')==True
            u=iou(box['bbox_xyxy'],r['target_box_xyxy_px']) if ok else 0
            row[arm+'_valid']=int(valid);row[arm+'_box_valid']=int(ok)
            row[arm+'_iou']=u;row[arm+'_loc50']=int(u>=.5)
        row['history_minus_single']=row['history']-row['single']
        row['history_minus_bottom']=row['history']-row['bottom']
        data.append(row)
    assert len(data)==len(refs)==len({x['item'] for x in data})
    tab=[]
    for label,sub in [('all',data),('multiple',[x for x in data if x['people']>1]),('single_candidate',[x for x in data if x['people']==1]),('bottom_not_perfect',[x for x in data if x['bottom']<1])]+[(f'{k/2:g}-{(k+1)/2:g}s',[x for x in data if k/2<x['seconds']<=(k+1)/2]) for k in range(4)]:
        if not sub:continue
        for metric in list(data[0])[4:]:
            groups=defaultdict(list)
            for x in sub:groups[x['clip']].append(x[metric])
            tab.append(dict(subset=label,metric=metric,frames=len(sub),frame_mean=round(mean(x[metric] for x in sub),5),**estimate(mean(v) for v in groups.values())))
    return tab,data
if __name__=='__main__':
    a,b,o=map(Path,sys.argv[1:]);o.mkdir(exist_ok=True)
    csvout(o/'photo_ci.csv',photos(a));t,d=video(b)
    csvout(o/'video_ci.csv',t);csvout(o/'video_rows.csv',d)
