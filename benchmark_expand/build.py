"""CPU-only selection. No predictions, relation labels or official store writes."""
import argparse,base64,csv,hashlib,io,json,math,random,re,shutil,zipfile
from collections import Counter,defaultdict
from pathlib import Path,PurePosixPath
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def rows(p):return [json.loads(l) for l in Path(p).read_text(encoding='utf-8-sig').splitlines() if l.strip()]
def dump(v):return json.dumps(v,ensure_ascii=False,allow_nan=False)
def write(p,v):p.write_text(dump(v)+'\n',encoding='utf-8')
def lines(p,vs):
    with p.open('w',encoding='utf-8') as f:
        for v in vs:f.write(dump(v)+'\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def group(s):
    m=re.fullmatch(r'(\d{6}_\d{6})_[KV](?:\(\d+\))?',s)
    if not m:raise ValueError('recording '+s)
    return m[1]
def csvout(p,data):
    if not data:return
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)

def rings(x):
    if isinstance(x,list) and x and all(isinstance(v,dict) and 'x' in v and 'y' in v for v in x):
        yield [[v['x'],v['y']] for v in x]
    elif isinstance(x,(list,dict)):
        for child in (x.values() if isinstance(x,dict) else x):yield from rings(child)

def objects(d,w,h,full):
    cats=defaultdict(list)
    for c in d['category']:cats[str(c['id'])].append(c['name'])
    used=set()
    for a in d['annotations']:
        k=str(a['category_id']);i=str(a['id'])
        if i in used or k not in cats or a.get('image_id')!=d['images'][0]['id']:raise ValueError('ambiguous annotation')
        used.add(i)
        x,y,b,t=a['bbox']
        if not (0<=x<x+b<=w+1 and 0<=y<y+t<=h+1):raise ValueError('invalid box')
        name={1:'pedestrian',97:'pedestrian',98:'pedestrian',3:'car',8:'truck_bus',2:'two_wheeler',99:'personal_mobility',51:'parking',52:'speed_bump',100:'crosswalk',12:'traffic_sign',10:'traffic_light'}.get(int(k),'source_'+k)
        obj=dict(id=i,category=name,source_id=k,source_names=cats[k],box=[x/w,y/h,min(1,(x+b)/w),min(1,(y+t)/h)],crowd=bool(a.get('iscrowd')))
        if full:
            poly=[];bad=0
            for ring in rings(a.get('segmentation')):
                if len(ring)<3 or any(not (0<=u<=w and 0<=v<=h) for u,v in ring):bad+=1;continue
                poly.append([[u/w,v/h] for u,v in ring])
            obj.update(rings=poly,invalid_rings=bad,polygon_reviewed=False,raw=a)
        yield obj

def metadata(d,name):
    m,=d['images'];w,h=m['width'],m['height']
    parts=PurePosixPath(m['file_name'].replace('\\','/')).parts
    if d['png_filename']!=name or parts[-2:]!=('image_F',name) or group(parts[-4])!=group(parts[-3]) or min(w,h)<=0:raise ValueError('metadata')
    obs=list(objects(d,w,h,False))
    people=[o for o in obs if o['category']=='pedestrian']
    mobile=[o for o in obs if o['category'] in ('pedestrian','car','truck_bus','two_wheeler','personal_mobility')]
    def central(o):
        x,y,u,v=o['box'];return .32<=(x+u)/2<=.68 and v>=.44
    small=any((o['box'][2]-o['box'][0])*(o['box'][3]-o['box'][1])<.01 for o in people)
    return dict(recording=group(parts[-3]),segment=parts[-3],width=w,height=h,
        road=str(d.get('road')),time=str(d.get('time')),weather=str(d.get('weather')),camera=name[1],
        people=len(people),small_person=small,central_sparse=not any(map(central,mobile)),
        parking=any(o['category']=='parking' for o in obs),objects=len(obs))

def order(pool,n):
    # Balance recording coverage first. Proxies guide sampling only, never assign P/A/U.
    pool=list(pool);random.Random(1210).shuffle(pool)
    hist=Counter();fields=['road','weather','time','camera','small_person','central_sparse','parking']
    for j in range(min(n,len(pool))):
        def rank(r):
            return (hist['g',r['recording']],sum(1/(1+hist[f,r[f]])*-1 for f in fields))
        best=min(range(len(pool)),key=lambda i:rank(pool[i]))
        r=pool.pop(best);yield r
        hist['g',r['recording']]+=1
        for f in fields:hist[f,r[f]]+=1

def page(p,items):
    s=Path(__file__).with_name('review.html').read_text()
    p.write_text(s.replace('__DATA__',dump(items).replace('<','\\u003c')),encoding='utf8')

def build(root,out,existing,limit=400):
    if out.exists():raise FileExistsError(out)
    old=[r for r in rows(existing) if r.get('data_kind')=='real']
    previous=read(root/'final_1210/diagnostic_input.json')['items']
    if len(old)!=12 or len(previous)!=12:raise ValueError('Expected 12 Dev + 12 diagnostic records')
    banned={group(r['source_group_id']) for r in old}
    seen={r['image_sha256'] for r in old+previous}
    for r in previous:
        p=Path(r['image_relpath'])
        if sha(root/'images'/p)!=r['image_sha256']:raise ValueError('prior hash mismatch')
        banned.add(metadata(read(root/'labels'/p.parent/(p.name+'.json')),p.name)['recording'])
    out.mkdir(parents=True);(out/'source').mkdir()
    pool=[];reject=[];counts=Counter();excluded=0
    for folder in ('K','V'):
        for p in sorted((root/'images'/folder).glob('*_F.png')):
            if p.name.startswith('._'):continue
            label=root/'labels'/folder/(p.name+'.json')
            try:
                m=metadata(read(label),p.name)
                counts['metadata_ok']+=1
                if m['recording'] in banned:excluded+=1;continue
                digest=sha(p)
                if digest in seen:raise ValueError('duplicate hash')
                with Image.open(p) as im:
                    if im.size!=(m['width'],m['height']):raise ValueError('resolution')
                    im.verify()
                seen.add(digest)
                pool.append(dict(item_id='ext_'+digest[:24],image_relpath=folder+'/'+p.name,image_sha256=digest,label_sha256=sha(label),**m))
            except (ValueError,TypeError,KeyError,IndexError,OSError,ZeroDivisionError) as e:
                reject.append(dict(file=p.name,reason=str(e)))
            if (len(pool)+len(reject))%250==0:print('eligible',len(pool),'excluded',excluded,'invalid',len(reject),flush=True)
    if not pool:raise ValueError('No eligible images: '+str(reject[:3]))
    chosen=list(order(pool,limit))
    selected=chosen[:50];review=[];qa=[];classes=Counter();ng=Counter()
    (out/'previews').mkdir()
    for j,r in enumerate(chosen):
        p=root/'images'/r['image_relpath'];label=root/'labels'/(r['image_relpath']+'.json')
        if sha(label)!=r['label_sha256']:raise ValueError('label changed')
        d=read(label);obs=list(objects(d,r['width'],r['height'],True))
        i=r['item_id'];ng[r['recording']]+=1
        r['role']='core_candidate' if j<30 else 'extension_candidate' if j<50 else 'source_only'
        classes.update(o['category'] for o in obs)
        write(out/'source'/(i+'.json'),dict(item_id=i,status='source_only',categories=d['category'],objects=obs))
        counts['with_rings']+=sum(bool(o['rings']) for o in obs)
        counts['invalid_rings']+=sum(o['invalid_rings'] for o in obs)
        if j<50 or (j-50)%18==0:
            with Image.open(p) as im:
                im=im.convert('RGB');im.thumbnail((1280,800));buf=io.BytesIO();im.save(buf,'JPEG',quality=87)
            compact=[{k:o[k] for k in ('id','category','box','rings')} for o in obs]
            row=dict(id=i,sha=r['image_sha256'],role=r['role'],objects=compact,image=base64.b64encode(buf.getvalue()).decode())
            if j<50:
                review.append(row)
                (out/'previews'/(i+'.jpg')).write_bytes(buf.getvalue())
                write(out/'previews'/(i+'.json'),compact)
            elif len(qa)<20:qa.append(row)
    lines(out/'inventory.jsonl',pool);csvout(out/'rejected.csv',reject);csvout(out/'selected.csv',chosen)
    lines(out/'selected.jsonl',chosen)
    for name,items in [('object',chosen),('core',selected[:30]),('extension',selected[30:])]:
        write(out/(name+'_input.json'),dict(items=[{k:r[k] for k in ('item_id','image_relpath','image_sha256')} for r in items]))
    # Visual similarity flags are a manual audit queue, never a claim of independence.
    def dh(p):
        with Image.open(p) as im:
            a=list(im.convert('L').resize((17,16)).getdata())
        return sum((a[j]>a[j+1])<<j for j in range(272) if j%17!=16)
    history=[(r['item_id'],dh(root/'images'/r['image_relpath'])) for r in old+previous]
    near=[]
    for r in chosen:
        h=dh(root/'images'/r['image_relpath'])
        for i,v in history:
            distance=(v^h).bit_count()
            if distance<=20:near.append(dict(item=r['item_id'],other=i,distance=distance))
        history.append((r['item_id'],h))
    csvout(out/'similarity_flags.csv',near)
    write(out/'review_index.json',[{k:r[k] for k in ('item_id','image_sha256','role','recording')} for r in selected])
    page(out/'review30.html',review[:30])
    if review[30:]:page(out/'extra20.html',review[30:])
    if qa:page(out/'source_check.html',qa)
    def table(rs):
        return dict(images=len(rs),recordings=len(set(r['recording'] for r in rs)),
            **{k:dict(Counter(str(r[k]) for r in rs)) for k in ('camera','road','weather','time','small_person','central_sparse','parking')})
    stats=dict(similarity_flags=len(near),status='candidate_not_frozen',prior_images=len(seen)-len(pool),excluded_recordings=sorted(banned),
        excluded_prior_group_images=excluded,rejected=len(reject),eligible=table(pool),source=table(chosen),
        core=table(selected[:30]),with_extension=table(selected),source_categories=dict(classes),checks=dict(counts),
        core_sha256=sha(out/'core_input.json'),source_index_sha256=sha(out/'selected.jsonl'))
    write(out/'stats.json',stats)
    card=Path(__file__).with_name('README.md').read_text()+'\n\n## 실제 생성 수량\n\n```json\n'+json.dumps(stats,ensure_ascii=False,indent=2)+'\n```\n'
    (out/'DATA_CARD.md').write_text(card,encoding='utf8')
    with zipfile.ZipFile(out/'ReviewPack.zip','w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.iterdir()):
            if p.suffix in ('.html','.md','.csv') or p.name in ('stats.json','selected.jsonl','review_index.json'):z.write(p,p.name)
    with zipfile.ZipFile(out/'SourceBenchmark.zip','w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.rglob('*')):
            if p.is_file() and p.suffix in ('.json','.jsonl','.md','.csv') and 'previews' not in p.parts:z.write(p,p.relative_to(out))
    print(json.dumps(stats,ensure_ascii=False,indent=2));print('PACKED',out)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args();build(a.root,a.out,ROOT/'backend/store/items.jsonl')
