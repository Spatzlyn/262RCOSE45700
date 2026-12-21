"""Read-only DSIK inventory and diagnosis. No inference or writes by default.
Run from the release repository or set --repo. See --help for custom paths.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path

REL = ('R1','R2','R3')
INDEX = '9f02cabd1d0b1d805148ddff45b9f60de112f772ac006198abd6ba12954b550f'
VEH = {'car','truck_bus','two_wheeler'}
PERSON = {'pedestrian'}

def require(ok, why):
    if not ok:
        raise ValueError(str(why))

def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))

def rows(p):
    with p.open(encoding='utf-8-sig') as fp:
        return [json.loads(s) for s in fp if s.strip()]

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def fraction(x,n):
    return f'{x}/{n} ({x/n:.1%})' if n else '해당 없음'

def approved(obj):
    out = {}
    require(str(obj.get('reviewer','')).strip(), '검토자 누락')
    for i,v in obj['answers'].items():
        if v.get('decision') == 'keep':
            require(all(v.get(k) in ('P','A','U') for k in REL), i)
            out[i] = tuple(v[k] for k in REL)
        else:
            require(v.get('decision') in ('hold','exclude') and
                    (v.get('reason') or v.get('note') or '').strip(), '보류/제외 사유 누락 '+i)
    return out

def cohorts(repo,root):
    b = root/'final_1210/benchmark_expansion'
    v = root/'final_1210/validation_v2'
    a = read(repo/'benchmark_expand/final100.json')
    require(sha(v/'approved120.json')==read(v/'review_lock.json')['sha'], '승인된 검수본과 해시 불일치')
    c = read(v/'approved120.json')
    with (repo/'benchmark_expand/validation/selection120.csv').open(encoding='utf-8-sig') as fp:
        sel = {x['item_id']:x['recording'] for x in csv.DictReader(fp)}
    old, val = set(a['answers']), set(c['answers'])
    require(not old & val and len(old)==100 and len(val)==120 and val==set(sel), '기존 묶음 확인 필요')
    dev, check = approved(a), approved(c)
    require(len(dev)==99 and len(check)==104, '기존 검수 수량 불일치')
    return b, v, old, sel, dev, check

def split(b,old,sel):
    index=b/'selected.jsonl'
    require(sha(index)==INDEX, '12월 10일 원천 인덱스 해시 불일치')
    data=rows(index)
    require(len(data)==400 and all(len({r[k] for r in data})==400 for k in
            ('recording','image_sha256','item_id')), '400장 중복 또는 누락')
    by={r['item_id']:r for r in data}
    require(old <= by.keys() and all(by[i]['recording']==rec for i,rec in sel.items()), '기존 ID 불일치')
    others=sorted((x for x in data if x['item_id'] not in old),
                  key=lambda r:hashlib.sha256(('1210-holdout-v1/'+r['recording']).encode()).digest())
    require({x['item_id'] for x in others[:120]}==set(sel) and len(others[120:])==180, '기존 선정 절차 불일치')
    return data,others[120:]

def stats(name,truth):
    n=len(truth)
    a=[t for t in truth.values() if t[0]=='A']
    cases=[
        ('두 항목 이상 있음',sum(t.count('P')>=2 for t in truth.values()),n),
        ('돌발 출현 지점과 사각지대 동시 존재',sum(t[1:]==('P','P') for t in truth.values()),n),
        ('통행제약 없음 중 돌발 출현 지점 존재',sum(t[1]=='P' for t in a),len(a)),
        ('통행제약 없음 중 돌발 출현 지점 또는 사각지대 존재',sum('P' in t[1:] for t in a),len(a)),
        ('통행제약 없음 중 두 단서 모두 존재',sum(t[1:]==('P','P') for t in a),len(a))]
    print(f'[{name}] 사진 {n}장 / 검수 문항 {n*3}개')
    for title,x,den in cases:
        print(' ',title,fraction(x,den))

def objects(b,truth):
    counts={}
    for i in truth:
        src=read(b/'source'/(i+'.json'))
        require(i==src['item_id'], '원천 객체 ID 불일치')
        cats={o['category'] for o in src['objects']}
        counts[i]=(bool(cats & (VEH|PERSON)),bool(cats & VEH),bool(cats & PERSON))
    for a,label in enumerate(('차량 또는 보행자','차량','보행자')):
        ids=[i for i,t in truth.items() if t[0]=='A']
        print('  통행제약 없음 중 '+label+' 주석 포함',fraction(sum(counts[i][a] for i in ids),len(ids)))
    print('  차량 범위는 승용차, 트럭/버스, 이륜차. 라벨 존재는 모델 검출 결과와 다름.')

def source(b):
    pool=rows(b/'inventory.jsonl')
    groups={r['recording'] for r in pool}
    require(len(pool)==len({r['image_sha256'] for r in pool}), '원천 사진 중복')
    print(f'[원천 자료] {len(pool):,}장 / 촬영 ID {len(groups):,}개 / 원천 객체 주석 {sum(x["objects"] for x in pool):,}개')
    people=[r for r in pool if r['people']>0]
    print('  보행자 주석이 있는 사진 중 2명 이상',fraction(sum(r['people']>=2 for r in people),len(people)))
    print('  보행자 주석이 있는 사진 중 화면 면적의 1% 미만인 보행자 박스 포함',fraction(sum(r['small_person'] for r in people),len(people)))
    print('  원천 통계에는 같은 촬영 내 여러 사진 포함. DSIK 검수 문항과 별개.')

def audit(repo,root):
    b,v,old,sel,dev,check=cohorts(repo,root)
    stats('개발',dev)
    stats('추가 검증',check)
    stats('구축 자료 합계 / 모델 성능 아님',{**dev,**check})
    if not (b/'selected.jsonl').exists():
        print('400장 인덱스 미확인',b/'selected.jsonl')
        return
    data,pending=split(b,old,sel)
    print('[미평가 후보]',len(pending),'장 / 기존 검토 220장 전부 제외 / 중복 촬영 ID 0')
    n=sum((root/'images'/r['image_relpath']).is_file() for r in pending)
    print('  서버에서 확인한 후보 원본',n,'장 / 실제 채점은 검수 후')
    if (b/'inventory.jsonl').is_file():
        source(b)
    if (b/'source').is_dir() and all((b/'source'/(i+'.json')).is_file() for i in [*dev,*check]):
        objects(b,{**dev,**check})
    else:
        print('  원천 객체 폴더 불완전, 객체 존재 대조 생략')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description='DSIK 원천 주석 및 검수 사진 집계 (읽기 전용)')
    parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parent)
    parser.add_argument('--root',type=Path,default=Path('/data/aihub_71784'))
    args=parser.parse_args()
    audit(args.repo,args.root)
