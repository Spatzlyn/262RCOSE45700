"""One review UI, two separately reported evaluation sets. Never infer approval."""
import argparse,base64,io,shutil,hashlib,json,csv
from collections import Counter
from .build import Path,read,rows,write,sha,dump,csvout
from .review import verify,KEYS
from PIL import Image
HERE=Path(__file__).parent
INDEX='9f02cabd1d0b1d805148ddff45b9f60de112f772ac006198abd6ba12954b550f'
SEED=HERE/'rechecked100.tsv'
HOT={4,5,13,17,23,25,33,34,47,51,52,53,57,58,59,60,62,65,76,77,80,81,83,85,94,96,97,98,100}
def hint(j,a):
    _,old,ids,_=(HERE/'seed100.tsv').read_text().splitlines()[j-1].split('\t')
    now=''.join(a[k] for k in KEYS)
    d=[f'R{k+1} {x} → {y}' for k,(x,y) in enumerate(zip(old,now)) if x!=y]
    if ids!=(','.join(a['ids']) or '-'):d.append('근거 번호 수정')
    if now[0]=='P' and not a['ids']:d.append('대상 번호 미지정 · 위치는 메모 참조')
    if j==51:d.append('유일한 R2 없음 후보 · 옹벽과 난간 확인')
    if j in {5,13,17,25,33,94}:d.append('진행 방향 확인 · 정하기 어려우면 보류')
    return ' · '.join(d) or '관계 판정 유지'
def key(mode):return hashlib.sha256((INDEX+sha(SEED)+mode).encode()).hexdigest()
def records(b):
    if sha(b/'selected.jsonl')!=INDEX:raise ValueError('Wrong selection or changed ordering')
    src=rows(b/'selected.jsonl');out=[]
    for j,l in enumerate(SEED.read_text().splitlines(),1):
        n,v,ids,note=l.split('\t');n=int(n);r=src[n-1];i=r['item_id']
        assert len(v)==3 and set(v)<=set('PAU')
        a=dict(id=i,sha=r['image_sha256'],ids=[] if ids=='-' else ids.split(','),note=note.replace(' | ','\n'),decision='pending',qc='',**dict(zip(KEYS,v)))
        out.append((j,n,r,a))
    if len(out)!=100 or len({r['recording'] for _,_,r,_ in out})!=100:raise ValueError('Coverage')
    return out
def render(b,o,preview=None):
    mode='preview' if preview else 'source'
    o.mkdir(exist_ok=True);ds=[];table=[]
    for j,n,r,a in records(b):
        i=a['id'];part='기본' if j<=50 else '대조'
        if preview:im,obs=preview(n)
        else:
            p=b.parent.parent/'images'/r['image_relpath']
            if sha(p)!=a['sha']:raise ValueError(i)
            raw=read(b/'source'/(i+'.json'))
            if raw['item_id']!=i:raise ValueError(i)
            obs=[{k:x[k] for k in ('id','category','box','rings')} for x in raw['objects']]
            with Image.open(p) as img:
                buf=io.BytesIO();img.convert('RGB').save(buf,'JPEG',quality=92);im=buf.getvalue()
        if not set(a['ids'])<={str(x['id']) for x in obs}:raise ValueError('Invalid evidence '+i)
        for x in obs:x['id']=str(x['id'])
        label=f'{part} · 검토 {j:03} · 원천 목록 {n:03}'
        state='/'.join(a[k] for k in KEYS)
        ds.append(dict(id=i,sha=a['sha'],label=label,priority=j in HOT,role=mode,round=key(mode),seed=a,objects=obs,image=base64.b64encode(im).decode(),prior=label+' · ' +hint(j,a)+'\nAI 초안 '+state+'\n'+a['note']))
        table.append(dict(review=j,source=n,group=part,status='AI_draft',id=i,recording=r['recording'],**{k:a[k] for k in KEYS},reason=a['note']))
    s=(HERE/'review100.html').read_text().replace('__MODE__','축소 미리보기 · 승인 불가' if preview else '최종 검토 · 원본 해상도 JPEG')
    (o/'Review100.html').write_text(s.replace('__DATA__',dump(ds).replace('<','\\u003c')))
    csvout(o/'draft100.csv',table)
    write(o/'draft100.json',dict(stage='AI_draft',round=key(mode),answers={d['id']:d['seed'] for d in ds}))
    print(o/'Review100.html')
def seal(b,p):
    rec=records(b);inputs=[{k:r[k] for k in ('item_id','image_relpath','image_sha256')} for _,_,r,_ in rec]
    a=verify(p,inputs,'resolution')
    if a['round']!=key('source'):raise ValueError('Use the full AWS review, not preview')
    out=b/('human100_'+sha(p)[:16]);out.mkdir(exist_ok=True)
    audit={};decisions=[]
    for name,start in [('base50',0),('contrast50',50)]:
        states={};groups={};keep=[];omit={}
        for j,n,r,seed in rec[start:start+50]:
            i=seed['id'];v=a['answers'][i]
            if v['id']!=i or not v['note'].strip():raise ValueError('Check note '+str(j))
            decisions.append(dict(review=j,source=n,part=name,decision=v['decision'],changed=','.join(k for k in KEYS if v[k]!=seed[k]),note=v['note']))
            if v['decision']!='keep':omit[i]=v['decision'];continue
            valid={str(x['id']) for x in read(b/'source'/(i+'.json'))['objects']}
            if not set(v['ids'])<=valid or (v['R1']!='P' and v['ids']):raise ValueError('Evidence '+str(j))
            keep.append(inputs[j-1]);states[i]={k:v[k] for k in KEYS};groups[i]=r['recording']
        audit[name]=dict(approved=len(keep),omitted=omit,counts={k:Counter(v[k] for v in states.values()) for k in KEYS},always_P=sum(v[k]=='P' for v in states.values() for k in KEYS),denominator=3*len(keep))
        if not keep:continue
        f=out/name/'sealed';f.mkdir(parents=True,exist_ok=True)
        write(f/'inputs.json',dict(items=keep))
        write(f/'states.json',dict(scope=name+' R1-R3 only',approver=a['reviewer'],method='AI-assisted human review',agreement=None,states=states,groups=groups,omitted=omit,draft_sha=sha(SEED),review_sha=sha(p)))
        write(f/'lock.json',{k:sha(f/k) for k in ('inputs.json','states.json')})
    shutil.copyfile(p,out/'human.json');shutil.copyfile(SEED,out/'rechecked100.tsv')
    csvout(out/'decisions.csv',decisions);write(out/'audit.json',audit);print(out)
def metrics(out):
    tab=[]
    for name in ('base50','contrast50'):
        f=out/name/'sealed'
        if not f.exists():continue
        states=read(f/'states.json')['states']
        with (f/'details.csv').open(encoding='utf-8-sig') as h:rr=list(csv.DictReader(h))
        for model in 'ab':
            for arm in ['compact','zoom']:
                for k in KEYS:
                    sub=[r for r in rr if (r['model'],r['arm'],r['relation'])==(model,arm,k)]
                    if len(sub)!=len(states) or {r['item'] for r in sub}!=set(states) or any(states[r['item']][k]!=r['expected'] for r in sub):raise ValueError('Mismatched results')
                    for c in ['all','P','A','U']:
                        t=[r for r in sub if c=='all' or r['expected']==c]
                        valid=[r for r in t if r['valid']=='True'];hit=sum(r['predicted']==r['expected'] for r in valid)
                        tab.append(dict(part=name,model=model,arm=arm,relation=k,target=c,n=len(t),invalid=len(t)-len(valid),correct=hit,strict=hit/len(t) if t else 'N/A',always_P=sum(r['expected']=='P' for r in t)/len(t) if t else 'N/A'))
    csvout(out/'by_state.csv',tab)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','seal','metrics']);p.add_argument('base',type=Path);p.add_argument('file',type=Path,nargs='?');a=p.parse_args()
    if a.action=='prepare':render(a.base,a.base/'review100')
    elif a.action=='seal':seal(a.base,a.file)
    else:metrics(a.base)
