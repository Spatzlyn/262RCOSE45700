"""Import a human-reviewed December batch without overwriting an earlier version."""
import argparse, collections, datetime, hashlib, json, os
from pathlib import Path

ROOT = Path('/data/aihub_71784/final_1210/validation_v2')

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def unique(pairs):
    result = dict(pairs)
    require(len(pairs)==len(result), 'duplicate JSON key')
    return result

def validate(d,kind,root):
    require(d.get('stage')=='approved' and str(d.get('reviewer') or '').strip(), 'Human approval and name required')
    require(d.get('assistance') and datetime.datetime.fromisoformat(d['reviewed_at'].replace('Z','+00:00')).tzinfo, 'Record assistance and UTC offset')
    photo = kind=='photo'
    source=json.loads((root/('new120.json' if photo else 'clips.json')).read_text())
    rows=source if photo else source['items']
    data=d['answers' if photo else 'clips']
    ids=[r['item_id' if photo else 'clip'] for r in rows]
    require(len(ids)==len(data) and set(ids)==set(data),'Review coverage mismatch')
    counts=collections.Counter()
    seen=set()
    for k,c in zip(ids,rows):
        r=data[k]
        decision=r.get('decision')
        require(decision in ('keep','exclude','hold') and str(r.get('reason') or '').strip(),k)
        counts[decision]+=1
        if decision!='keep':continue
        group=c['recording' if photo else 'group']
        require(group not in seen,'duplicate group '+str(group))
        seen.add(group)
        if photo:
            for name in ('R1','R2','R3'):
                require(r[name] in ('P','A','U'),k)
                counts[name+'_'+r[name]]+=1
            continue
        domain=r['domain']
        require(domain in ('local','transfer'),k)
        e=r['contact']
        times=c['times']
        require(type(e)==int and 1<=e<=len(times),k)
        keys={n for n,v in c['boxes'].items() if v and int(n)<e and 0<times[e-1]-times[int(n)-1]<=2.0000001}
        require(set(r['targets'])==keys,'Check all eligible frames '+k)
        accepted=0
        for n,v in r['targets'].items():
            if isinstance(v,str) and v.strip() and not v.strip().isdecimal():continue
            size=len(c['boxes'][n])
            require(type(v)==int and 1<=v<=size,k+' frame '+n)
            counts[domain+('_multiple' if size>1 else '_single')]+=1
            accepted+=1
        require(accepted,'Hold clips with no eligible targets '+k)
    require(seen,'No eligible cases')
    return dict(counts)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('kind',choices=['photo','video'])
    p.add_argument('file',type=Path)
    p.add_argument('--root',type=Path,default=ROOT)
    p.add_argument('--install',action='store_true')
    a=p.parse_args()
    raw=a.file.read_bytes()
    print(validate(json.loads(raw.decode('utf-8-sig'),object_pairs_hook=unique),a.kind,a.root))
    print('SHA256',hashlib.sha256(raw).hexdigest())
    if not a.install:return
    path=a.root/('approved120.json' if a.kind=='photo' else 'approved_video.json')
    if path.exists():
        require(path.read_bytes()==raw,'Different file exists. Preserve previous version and use separate evaluation directory.')
        print('Already installed',path)
        return
    import tempfile
    with tempfile.NamedTemporaryFile(dir=a.root) as f:
        f.write(raw)
        f.flush()
        os.link(f.name,path)
    print('Installed',path)

if __name__=='__main__':main()
