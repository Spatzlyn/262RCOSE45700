"""Compare two review files and seal adjudicated relation states only."""
import argparse,base64,math
from collections import Counter
from .build import Path,read,rows,write,sha,page,dump,csvout

KEYS=('R1','R2','R3')
def verify(p,items,stage):
    a=read(p)
    if a['stage']!=stage or not a['reviewer'].strip() or set(a['answers'])!={r['item_id'] for r in items}:
        raise ValueError('Check reviewer, stage and scene coverage: '+str(p))
    for r in items:
        v=a['answers'][r['item_id']]
        if v['sha']!=r['image_sha256'] or v['decision'] not in ('keep','hold','exclude'):
            raise ValueError('Incomplete '+r['item_id'])
        if v['decision']=='keep' and any(v[k] not in ('P','A','U') for k in KEYS):raise ValueError('Missing state '+v['id'])
        if (v['decision']!='keep' or v['qc']=='issue') and not v['note'].strip():raise ValueError('Reason needed '+v['id'])
    return a

def compare(base,part,first,second):
    group=read(base/(part+'_input.json'))['items']
    a,b=[verify(p,group,'review') for p in (first,second)]
    if a['reviewer']==b['reviewer']:raise ValueError('Use distinct, truthful reviewer IDs. Mark AI assistance.')
    token=sha(first)[:16]+sha(second)[:16]
    result=base/(part+'_review_'+token)
    result.mkdir(exist_ok=True)
    votes=[];conflicts=[];agreed={};pairs={k:[] for k in KEYS}
    for r in group:
        i=r['item_id'];x,y=a['answers'][i],b['answers'][i]
        keep=x['decision']==y['decision']=='keep'
        diff=[k for k in KEYS if x[k]!=y[k]]
        if keep:
            for k in KEYS:pairs[k].append((x[k],y[k]))
        conflict=not keep or diff or 'issue' in (x['qc'],y['qc'])
        votes.append(dict(item=i,first=x['decision'],second=y['decision'],states_a=''.join(x[k] for k in KEYS),states_b=''.join(y[k] for k in KEYS),resolve=bool(conflict)))
        if not conflict:agreed[i]={k:x[k] for k in KEYS};continue
        prior='검토 1 '+dump(x)+'\n검토 2 '+dump(y)+'\n최종 상태 세 개를 모두 선택하고 조정 근거를 메모하세요.'
        conflicts.append(dict(id=i,sha=r['image_sha256'],role=part,round=token,prior=prior,
            image=base64.b64encode((base/'previews'/(i+'.jpg')).read_bytes()).decode(),objects=read(base/'previews'/(i+'.json'))))
    csvout(result/'comparison.csv',votes)
    if conflicts:page(result/'resolve.html',conflicts)
    stats={}
    for k,p in pairs.items():
        n=len(p);same=sum(x==y for x,y in p)
        chance=sum(sum(x==v for x,y in p)*sum(y==v for x,y in p) for v in 'PAU')
        stats[k]=dict(n=n,same=same,kappa=(same*n-chance)/(n*n-chance) if n*n!=chance else None)
    write(result/'pair.json',dict(part=part,token=token,input_hash=sha(base/(part+'_input.json')),first=a,second=b,
        agreement=stats,agreed=agreed,resolve=[c['id'] for c in conflicts]))
    print(result,stats,'resolve',len(conflicts))

def seal(folder,approver,method,resolution):
    if not approver.strip():raise ValueError('Approver required')
    p=read(folder/'pair.json');base=folder.parent
    f=base/(p['part']+'_input.json')
    if sha(f)!=p['input_hash']:raise ValueError('Input changed')
    items=read(f)['items'];states=p['agreed'].copy();omitted={}
    if p['resolve']:
        if resolution is None:raise ValueError('Complete resolve.html first')
        r=verify(resolution,[v for v in items if v['item_id'] in p['resolve']],'resolution')
        if r['round']!=p['token']:raise ValueError('Wrong review round')
        for i,v in r['answers'].items():
            if not v['note'].strip():raise ValueError('Document decision '+i)
            if v['decision']=='keep':states[i]={k:v[k] for k in KEYS}
            else:omitted[i]=v['decision']
    index={r['item_id']:r for r in rows(base/'selected.jsonl')}
    if sha(base/'selected.jsonl')!=read(base/'stats.json')['source_index_sha256']:raise ValueError('Changed index')
    kept=[r for r in items if r['item_id'] in states]
    if not kept:raise ValueError('No approved states')
    frozen=folder/'sealed';frozen.mkdir()
    write(frozen/'inputs.json',dict(items=kept))
    write(frozen/'states.json',dict(scope='R1-R3 states only',approver=approver,method=method,states=states,
        omitted=omitted,groups={i:index[i]['recording'] for i in states},agreement=p['agreement'],
        pair_sha=sha(folder/'pair.json'),resolution_sha=sha(resolution) if resolution else None))
    write(frozen/'lock.json',{k:sha(frozen/k) for k in ('inputs.json','states.json')})
    print(frozen,'approved',len(kept),'excluded',len(omitted),'recordings',len({index[i]['recording'] for i in states}))

if __name__=='__main__':
    p=argparse.ArgumentParser();s=p.add_subparsers(dest='cmd',required=True)
    q=s.add_parser('compare');q.add_argument('base',type=Path);q.add_argument('part',choices=['core','extension'])
    q.add_argument('first',type=Path);q.add_argument('second',type=Path)
    q=s.add_parser('seal');q.add_argument('folder',type=Path);q.add_argument('approver')
    q.add_argument('method',choices=['AI-assisted','joint','independent-human']);q.add_argument('--resolution',type=Path)
    a=vars(p.parse_args());cmd=a.pop('cmd');globals()[cmd](**a)
