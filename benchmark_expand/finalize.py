"""Single final pass on an AI-assisted draft. Never claims two independent reviews."""
import argparse,base64
from .build import Path,read,rows,sha,write,page,dump
from .review import KEYS,verify

def prepare(base,part,draft):
    data=read(draft)
    if data.get('stage')!='AI_draft':raise ValueError('AI_draft required')
    items=read(base/(part+'_input.json'))['items']
    if set(data['answers'])!={i['item_id'] for i in items}:raise ValueError('Draft coverage mismatch')
    pack=[]
    for r in items:
        i=r['item_id'];a=data['answers'][i]
        if a['sha']!=r['image_sha256']:raise ValueError(i)
        seed=dict(a,id=i,decision='pending',qc='',ids=a.get('ids',[]),note=a.get('note',''))
        pack.append(dict(id=i,sha=r['image_sha256'],role=part,round=sha(draft),prior='AI 검토 초안 · 사진과 대조 후 최종 사용 여부를 선택하세요.\n'+seed['note'],
            seed=seed,image=base64.b64encode((base/'previews'/(i+'.jpg')).read_bytes()).decode(),objects=read(base/'previews'/(i+'.json'))))
    page(base/(part+'_final.html'),pack)

def seal(base,part,draft,review):
    items=read(base/(part+'_input.json'))['items']
    a=verify(review,items,'resolution')
    if a['round']!=sha(draft) or read(draft).get('stage')!='AI_draft':raise ValueError('Wrong draft')
    if sha(base/'selected.jsonl')!=read(base/'stats.json')['source_index_sha256']:raise ValueError('Index changed')
    idx={r['item_id']:r for r in rows(base/'selected.jsonl')}
    expected=[{k:r[k] for k in ('item_id','image_relpath','image_sha256')} for r in list(idx.values())[slice(0,30) if part=='core' else slice(30,50)]]
    if items!=expected:raise ValueError('Changed candidates')
    keep=[];states={};omit={}
    for r in items:
        i=r['item_id'];v=a['answers'][i]
        if v['decision']=='keep':
            keep.append(r);states[i]={k:v[k] for k in KEYS}
        else:omit[i]=v['decision']
    if not keep:raise ValueError('No approved scenes')
    folder=base/(part+'_final_'+sha(review)[:12])/'sealed';folder.mkdir(parents=True)
    write(folder/'inputs.json',dict(items=keep))
    write(folder/'states.json',dict(scope='R1-R3 states only',approver=a['reviewer'],method='AI-assisted, single final human review',
        agreement=None,states=states,omitted=omit,groups={i:idx[i]['recording'] for i in states},draft_sha=sha(draft),review_sha=sha(review)))
    write(folder/'lock.json',{k:sha(folder/k) for k in ('inputs.json','states.json')})
    print(folder)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','seal']);p.add_argument('base',type=Path)
    p.add_argument('part',choices=['core','extension']);p.add_argument('draft',type=Path);p.add_argument('--review',type=Path)
    a=p.parse_args()
    if a.action=='prepare':prepare(a.base,a.part,a.draft)
    else:seal(a.base,a.part,a.draft,a.review)
