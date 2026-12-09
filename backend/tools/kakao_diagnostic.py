"""Separate PM state diagnostic. Never writes official store or changes review flags."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
VERSION = "1.1-review"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


PIN='c9ae9321726b23c3f751a7bb6422805c7992de3cce4031a1195189708afc13ae'


def inspect(ref, record):
    from backend.scorer.score import check_format, load_schema, match_boxes
    from backend.scorer.v11.instances import _entries, category, size_group, valid_box
    fmt=check_format(ref['item_id'],record,load_schema(VERSION))
    pred=fmt['parsed']['track1'] if fmt['valid'] else {}
    states={}
    for rel in ('R1','R2','R3'):
        gt=ref['relations'][rel]['state']
        got=pred.get('relations',{}).get(rel,{}).get('state')
        states[rel]=dict(gt=gt,pred=got,hit=gt==got)
    gt,_=_entries(ref,'R1')
    pp,_=_entries(pred,'R1')
    pairs=match_boxes([e for e in pp if valid_box(e.get('bbox_xyxy_norm'))],gt,.5,kind_key='class')['pairs']
    hits={p['reference_id'] for p in pairs}
    objects=[dict(id=e['object_id'],category=category(e,'R1'),size=size_group(e),box=e['bbox_xyxy_norm'],
                  outcome='hit' if e['object_id'] in hits else 'unmatched' if fmt['valid'] else 'response_failure') for e in gt]
    return dict(item=ref['item_id'],status=fmt['prediction_status'],errors=fmt['errors'],states=states,provisional_objects=objects)


def summarize(rows):
    from backend.tools.kakao_pair import ratio
    result={'최초 응답 유효':ratio(sum(r['status']=='valid' for r in rows),len(rows))}
    for k in ['R1','R2','R3','전체']:
        vals=[v['hit'] for r in rows for rel,v in r['states'].items() if k in (rel,'전체')]
        result[k+' 상태']=ratio(sum(vals),len(vals))
    objs=[o for r in rows for o in r['provisional_objects']]
    for field in ('category','size'):
        for key in sorted({o[field] for o in objs}):
            c=Counter(o['outcome'] for o in objs if o[field]==key)
            result[key+' 잠정 일치']=ratio(c['hit'],sum(c.values()))
            result[key+' 유효 출력 미일치 / 응답 실패']=str(c['unmatched'])+' / '+str(c['response_failure'])
    return result


def recover(images, refs):
    """Match exact bytes only. This index cannot replace a reviewed split."""
    wanted = {r['image_sha256']: r['item_id'] for r in refs}
    if len(wanted) != len(refs):
        raise ValueError('Duplicate image hash')
    found = {}
    for path in sorted(images.rglob('*')):
        if path.suffix.lower() != '.png' or not path.is_file():
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in wanted:
            iid = wanted[digest]
            if iid in found or not path.resolve().is_relative_to(images.resolve()):
                raise ValueError('Ambiguous or external image '+iid)
            found[iid] = dict(item_id=iid, image_sha256=digest,
                              image_relpath=path.relative_to(images).as_posix())
            print('Matched', len(found), '/', len(refs), flush=True)
    if len(found) != len(wanted):
        raise ValueError('Missing exact images: '+str(sorted(set(wanted.values())-set(found))))
    return found


def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['prepare','report'])
    p.add_argument('root',type=Path)
    a=p.parse_args()
    root=a.root
    src=root/'consensus_proposal.jsonl'
    if hashlib.sha256(src.read_bytes()).hexdigest()!=PIN:
        raise ValueError('Use unchanged PM reference file')
    refs=[json.loads(l)['reference'] for l in src.read_text().splitlines()]
    source=root/'selection/items_proposed.jsonl'
    cached=root/'diagnostic_image_index.json'
    if cached.exists():
        catalog=read(cached)
    elif source.exists():
        catalog={r['item_id']:r for r in map(json.loads,source.read_text().splitlines())}
    elif a.action=='prepare':
        print('No catalog here. Checking original PNG hashes for diagnostic use only.',flush=True)
        catalog=recover(root.parent/'images',refs)
        with cached.open('x') as f:
            json.dump(catalog,f)
    else:
        raise ValueError('Prepare diagnostic inputs first')
    items=[]
    for r in refs:
        row=catalog[r['item_id']]
        if row['image_sha256']!=r['image_sha256']:
            raise ValueError('Image mismatch')
        items.append({k:row[k] for k in ('item_id','image_sha256','image_relpath')})
    manifest=dict(schema_version=VERSION,split_version='pm-state-1210',scope='diagnostic',freeze_hash=None,items=items)
    path=root/'diagnostic_input.json'
    if a.action=='prepare':
        if path.exists() and read(path)==manifest:
            print('Existing matching diagnostic manifest retained')
            return
        with path.open('x') as f:
            json.dump(manifest,f)
        return
    if read(path)!=manifest:
        raise ValueError('Changed input')
    from backend.tools.kakao_pair import SELECTED
    from backend.scorer.score import canonical_hash
    runs=[]
    settings=[]
    names=[]
    for key in 'ab':
        d=root/f'model/kakao_diag_{key}'
        m=read(d/'run.json')
        if (read(d/'manifest.json')!=manifest or m['manifest_sha256']!=canonical_hash(manifest)
            or m['prompt']['instance_instruction_sha256']!=SELECTED or m['response_policy']!='first_response'):
            raise ValueError('Unmatched settings')
        settings.append((m['prompt'],m['decoding'],m['model']['quantization']))
        names.append(m['model']['model_id'])
        rows=[]
        for r in refs:
            rec=read(d/'predictions'/(r['item_id']+'.json'))
            if rec['attempt']!=1 or rec['input_sha256']!=r['image_sha256'] or rec['item_id']!=r['item_id'] or rec.get('parsed') is not None:
                raise ValueError('Invalid first response')
            rows.append(inspect(r,rec))
        runs.append(rows)
    if settings[0]!=settings[1] or names[0]==names[1]:
        raise ValueError('Need different models with identical settings')
    u,v=map(summarize,runs)
    lines=['# PM 승인 상태 진단 · 공식 독립 Test 점수 미산출','',f'A {names[0]} / B {names[1]}',
           '','항상 P 기준 29/36. 객체는 검토안과의 잠정 일치만 표시. 클래스 일치 및 Box IoU 0.5 이상 일대일 대응. 응답 실패도 분모에 포함.',
           '','| 항목 | A | B |','|---|---:|---:|']+[f'| {k} | {s} | {v[k]} |' for k,s in u.items()]
    for x,y in zip(*runs):
        lines+=['','### '+x['item'],f"응답 A {x['status']} / B {y['status']}",'']
        for k,t in x['states'].items():
            lines.append(f"- {k} 정답 {t['gt']} / A {t['pred']} / B {y['states'][k]['pred']}")
        for i,j in zip(x['provisional_objects'],y['provisional_objects']):
            if i['outcome']!=j['outcome']:
                lines.append(f"- {i['category']} {i['id']} {i['size']} · A {i['outcome']} / B {j['outcome']}")
    out=root/'diagnostic_report'
    out.mkdir()
    (out/'comparison.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (out/'details.json').write_text(json.dumps(runs,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':
    main()
