"""Seal one human export. Never use draft labels to fill missing reviews."""
import argparse,shutil
from collections import Counter
from .build import Path,read,rows,write,sha
from .review import verify,KEYS

def seal(b,d,p):
    src=list(rows(b/'selected.jsonl'))[:50]
    if sha(b/'selected.jsonl')!=read(b/'stats.json')['source_index_sha256']:raise ValueError('Index mismatch')
    inputs=[{k:r[k] for k in ('item_id','image_relpath','image_sha256')} for r in src]
    ai=read(d)
    if len(inputs)!=50 or len(set(r['recording'] for r in src))!=50 or ai['stage']!='AI_draft':raise ValueError('Wrong batch')
    a=verify(p,inputs,'resolution')
    if a['round']!=sha(d) or set(ai['answers'])!=set(a['answers']):raise ValueError('Wrong draft')
    keep=[];states={};omit={};groups={};changed=[]
    for r,x in zip(src,inputs):
        i=x['item_id'];v=a['answers'][i];u=ai['answers'][i]
        if u['sha']!=x['image_sha256'] or v['id']!=i or not v['note'].strip():raise ValueError(i)
        if v['decision']!='keep':omit[i]=v['decision'];continue
        if v['R1']!='P' and v['ids']:raise ValueError('Clear old R1 IDs '+i)
        keep.append(x);groups[i]=r['recording'];states[i]={k:v[k] for k in KEYS}
        changed.extend([i+'/'+k for k in KEYS if v[k]!=u[k]])
    if not keep:raise ValueError('No approved scenes')
    out=b/('batch_'+sha(p)[:16]);f=out/'sealed';f.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(p,out/'human.json');shutil.copyfile(d,out/'draft.json')
    write(f/'inputs.json',dict(items=keep))
    write(f/'states.json',dict(scope='R1-R3 only',approver=a['reviewer'],method='AI-assisted human review',agreement=None,states=states,groups=groups,omitted=omit,draft_sha=sha(d),review_sha=sha(p)))
    write(f/'lock.json',{k:sha(f/k) for k in ('inputs.json','states.json')})
    write(out/'audit.json',dict(approved=len(keep),omitted=omit,changed=changed,counts={k:Counter(v[k] for v in states.values()) for k in KEYS},always_P=sum(v[k]=='P' for v in states.values() for k in KEYS),denominator=3*len(keep)))
    print(f)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('base','draft','review'):p.add_argument(k,type=Path)
    a=p.parse_args();seal(a.base,a.draft,a.review)
