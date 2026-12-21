"""DSIK supplemental image task. Reads the AI Hub 71784 archive locally, no GPU.
The 203 team-reviewed images are a subset. This does NOT label R1/R2/R3.
"""
import argparse
import csv
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import struct

ROOT=Path('/data/aihub_71784')
OUT=Path.home()/'dsik10k-1216'
PERSON_IDS={1,97,98}  # Same mapping as benchmark_expand/build.py
CLASSES=('none','one_left','one_right','many_left','many_right','both_sides')
COUNTS=(0,1,1,2,2,2)
SIDES=(0,1,2,1,2,3)
def check(ok, reason):
    if not ok: raise ValueError(reason)

def load(f):
    return json.loads(f.read_text(encoding='utf-8-sig'))

def digest(b):
    return hashlib.sha256(b).hexdigest()

def js(v):
    return json.dumps(v,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))

def lines(f):
    with f.open(encoding='utf-8-sig') as stream:
        return [json.loads(s) for s in stream if s.strip()]

def freeze(f,content):
    if f.exists():
        check(f.read_bytes()==content, '다른 실행 조건 또는 데이터 변경. 기존 파일은 보존했습니다. '+str(f))
    else:
        temp=f.with_name(f.name+f'.{os.getpid()}.part')
        temp.write_bytes(content)
        try:
            os.link(temp,f)
        except FileExistsError:
            check(f.read_bytes()==content,'다른 작업과 충돌')
        finally:
            temp.unlink(missing_ok=True)

def rate(x,n):
    return f'{x:,}/{n:,} ({x/n:.1%})' if n else 'N/A'

def classify(centers):
    if not centers: return 0
    left=any(x<.5 for x in centers)
    right=any(x>=.5 for x in centers)
    if left and right: return 5
    return (1 if left else 2)+(2 if len(centers)>1 else 0)

def label(d,filename,w,h):
    # Do not recover an identity from the model output or from a nearby image.
    im,=d['images']
    names=[PurePosixPath(str(s).replace(chr(92),'/')).name for s in
           (d.get('png_filename'),im.get('file_name')) if s]
    check(names and all(n==filename for n in names),'image_name')
    check((w,h)==(im['width'],im['height']) and min(w,h)>0,'resolution')
    ids=set()
    cats={int(c['id']) for c in d['category']}
    centers=[]
    small=False
    crowd=False
    for a in d['annotations']:
        k=int(a['category_id'])
        check(a['image_id']==im['id'] and k in cats and str(a['id']) not in ids, 'annotation_identity')
        ids.add(str(a['id']))
        if k not in PERSON_IDS: continue
        x,y,b,t=map(float,a['bbox'])
        check(all(map(math.isfinite,(x,y,b,t))) and 0<=x<x+b<=w+1 and 0<=y<y+t<=h+1,'person_bbox')
        crowd |= str(a.get('iscrowd',0)).lower() in ('true','1','1.0')
        centers.append((x+min(w,x+b))/(2*w))
        small |= ((min(w,x+b)-x)*(min(h,y+t)-y) < .01*w*h)
    return dict(objects=len(ids),people=len(centers),small=small,gt=classify(centers),
                crowd=crowd,recording=recording(im.get('file_name','')))

def recording(path):
    part=PurePosixPath(str(path).replace(chr(92),'/')).parts
    rec={p[:13] for p in part if re.fullmatch(r'\d{6}_\d{6}_[KV](?:\(\d+\))?',p)}
    return next(iter(rec)) if len(rec)==1 else ''

def describe(data):
    print(f'전방 원천 사진 {len(data):,}장',dict(Counter(r['path'].split('/')[0] for r in data)))
    for source in ('all','inventory','other','metadata'):
        x=[r for r in data if source=='all' or r['pool']==source]
        if not x: continue
        valid=[r for r in x if r.get('gt') is not None]
        ok=[r for r in valid if not r['crowd']]
        pos=[r for r in ok if r['people']>0]
        msg={'all':'전체','inventory':'기존 선별 가능','other':'기존 촬영 등','metadata':'기존 메타데이터 제외'}[source]
        print(f'[{msg}] 사진 {len(x):,} / 원천 라벨 일치 {len(valid):,} / 인원 및 좌우 판정 가능 {len(ok):,}')
        if source!='all': continue
        print('원천 객체 주석',format(sum(r['objects'] for r in valid),','),'개 / 보행자 주석',format(sum(r['people'] for r in valid),','),'개')
        print('보행자 포함',rate(len(pos),len(ok)))
        print('보행자 포함 사진 중 2명 이상',rate(sum(r['people']>=2 for r in pos),len(pos)))
        print('보행자 포함 사진 중 양쪽 모두에 등장',rate(sum(r['gt']==5 for r in pos),len(pos)))
        print('보행자 포함 사진 중 화면 면적 1% 미만 보행자 상자 포함',rate(sum(r['small'] for r in pos),len(pos)))
        print('채점 제외 사유',dict(Counter(r['error'] for r in data if r.get('error'))),'군중 주석 사진',len(valid)-len(ok))
        print('정답 분포',dict(sorted(Counter(r['gt'] for r in ok).items())))
    print('원천 라벨 기반 보조 실험. 같은 촬영의 여러 프레임 포함. DSIK 공간 관계 수작업 검수 건수와 구분.')

def prepare(root=ROOT,out=OUT):
    os.umask(0o077)
    out.mkdir(parents=True,exist_ok=True)
    base=root/'final_1210/benchmark_expansion'
    known={r['image_relpath']:r for r in lines(base/'inventory.jsonl')}
    with (base/'rejected.csv').open(encoding='utf-8-sig') as fp:
        excluded={r['file'] for r in csv.DictReader(fp)}
    imgs=[p for k in ('K','V') for p in sorted((root/'images'/k).glob('*_F.png')) if not p.name.startswith('._')]
    check(imgs,'전방 이미지 없음')
    result=[]
    for idx,p in enumerate(imgs,1):
        rel=p.relative_to(root/'images').as_posix()
        old=known.get(rel)
        r=dict(path=rel,pool='inventory' if old else 'metadata' if p.name in excluded else 'other',
               image_sha256=old['image_sha256'] if old else '',size=p.stat().st_size,mtime_ns=p.stat().st_mtime_ns)
        try:
            with p.open('rb') as f: header=f.read(24)
            check(header[:8]==b'\x89PNG\r\n\x1a\n' and header[12:16]==b'IHDR','png_header')
            w,h=struct.unpack('>II',header[16:24])
            raw=(root/'labels'/(rel+'.json')).read_bytes()
            r['label_sha256']=digest(raw)
            info=label(json.loads(raw.decode('utf-8-sig')),p.name,w,h)
            if old:
                check(old['label_sha256']==r['label_sha256'] and old['people']==info['people'] and
                      old['objects']==info['objects'] and old['recording']==info['recording'],'inventory_mismatch')
            r.update(info)
        except (OSError, ValueError, KeyError, IndexError, TypeError, struct.error) as e:
            r['error']=str(e)[:95]
        result.append(r)
        if idx%2000==0: print('대조',idx,'/',len(imgs),flush=True)
    describe(result)
    check(len({r['path'] for r in result})==len(result),'경로 중복')
    check(not any('error' in x for x in result if x['pool']=='inventory'),'기존 8,943장과 불일치. 원인 확인 후 재실행')
    freeze(out/'index.jsonl',''.join(js(r)+'\n' for r in result).encode())
    print('INDEX_READY',out/'index.jsonl',flush=True)
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description='AI Hub 전방 사진의 보행자 수와 화면 좌우 정답 대조')
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--out',type=Path,default=OUT)
    args=parser.parse_args()
    prepare(args.root,args.out)
