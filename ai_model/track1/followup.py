"""Post-hoc paired diagnostic. Only score() reads reference labels."""
import argparse
import hashlib
import json
import math
import re
import time
import zipfile
from collections import Counter
from pathlib import Path

from PIL import Image
from ai_model.track1.run_final_comparison import check_inputs, load_model
from backend.scorer.score import canonical_hash, check_format, load_schema, match_boxes
from backend.scorer.v11.instances import _entries, category, size_group, valid_box

REL = ('R1','R2','R3')
CLASSES = 'car truck powered_two_wheeler bicycle pedestrian personal_mobility other traffic_cone stored_items bag_or_bundle'.split()
PROMPT = """생활도로에서 보이는 도로를 따라 전진하는 장면이다. 첫 사진이 전체 화면이다.
추가 사진이 있다면 같은 시점의 왼쪽 위, 오른쪽 위, 왼쪽 아래, 오른쪽 아래 순서의 확대 화면이다. 각 확대 화면은 원본 폭과 높이의 60%로 서로 겹친다. 같은 대상을 한 번만 기록한다.
D는 도로 경계와 전진 의도로 파악한 진행 공간이다. 물체를 피하도록 D를 바꾸지 않는다.
P는 있음, A는 없음, U는 판단 불확실이다. 각 관계를 독립적으로 판단한다.
R1 점유. 보이는 발 또는 바퀴 등 접지가 D 안에 있는 사람, 차량, 장애물이 하나라도 확인되면 P. 박스 하단으로 접지를 대신하지 않는다. 모두 밖이면 A, 확인 불가이면 U.
R2 연결부. D로 실제 이어지는 골목, 차량 출입구, 주차 공간, 보행 출입문이 확인되면 P. 충분히 보이나 없으면 A. 경계 연결이 불명확하면 U.
R3 시야 가림. 전방 도로 연장부 또는 측방 진입 가능 공간이 물체, 건물, 선형 때문에 물리적으로 가려지면 P. 측방 연결부가 확정되지 않아도 가림은 가능하다. 둘 다 없으면 A, 나머지는 U. 화질 저하만으로 P를 주지 않는다.
JSON 객체 하나만 출력한다. 설명, 코드 블록, 다른 키는 금지한다. 필수 키 R1, R2, R3의 값은 각각 문자열 P, A, U 중 하나이다. 네 번째 필수 키 objects는 배열이다.
R1이 P이면 D를 확실히 점유하는 모든 대상에 대해 {"class":종류 문자열,"box":[xmin,ymin,xmax,ymax]}를 배열에 넣는다. 그 외에는 빈 배열이다.
좌표는 반드시 첫 전체 사진 기준 0~1 실수로 왼쪽 위 원점에서 오른쪽으로 x, 아래로 y가 증가한다. 보이는 객체 전체를 감싼다. 확대 사진 내부 좌표는 사용하지 않는다.
허용 종류 """ + ', '.join(CLASSES)
PIN='c9ae9321726b23c3f751a7bb6422805c7992de3cce4031a1195189708afc13ae'


def read(p):
    return json.loads(p.read_text(encoding='utf8'))


def save(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
    tmp.replace(p)


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def views(im,zoom):
    w,h=im.size
    a,b=round(.6*w),round(.6*h)
    rects=[(0,0,w,h)]
    if zoom:
        rects.extend((x,y,x+a,y+b) for y in (0,h-b) for x in (0,w-a))
    return [im.crop(r) for r in rects],rects


def generate(proc,model,gemma4,images,settings):
    import torch
    from transformers import set_seed
    content=[dict(type='image') for _ in images]+[dict(type='text',text=PROMPT)]
    rendered=proc.apply_chat_template([dict(role='user',content=content)],tokenize=False,
        add_generation_prompt=True,**({'enable_thinking':False} if gemma4 else {}))
    data=proc(text=rendered,images=images if gemma4 else [images],return_tensors='pt',
              **({'images_kwargs':{'max_soft_tokens':280}} if gemma4 else {}))
    data={k:v.to('cuda:0',dtype=torch.bfloat16) if v.is_floating_point() else v.to('cuda:0') for k,v in data.items()}
    set_seed(settings['seed'])
    start=time.monotonic()
    with torch.inference_mode():
        out=model.generate(**data,max_new_tokens=settings['max_new_tokens'],do_sample=False,max_time=settings['timeout_s'])
    tokens=out[0,data['input_ids'].shape[1]:]
    elapsed=time.monotonic()-start
    eos=model.generation_config.eos_token_id
    ended=len(tokens)>0 and int(tokens[-1]) in (eos if isinstance(eos,list) else [eos])
    timeout=not ended and len(tokens)<settings['max_new_tokens'] and elapsed>=settings['timeout_s']*.98
    return dict(status='timeout' if timeout else 'ok',output_text=proc.decode(tokens,skip_special_tokens=True),
        raw_text=proc.decode(tokens,skip_special_tokens=False),generated_tokens=len(tokens),seconds=elapsed,
        prompt_hash=hashlib.sha256(rendered.encode()).hexdigest())


def run(root,out,key,checkpoint):
    import torch,transformers
    manifest=read(root/'diagnostic_input.json')
    paths=check_inputs(manifest,root.parent/'images')
    base=read(root/f'model/kakao_diag_{key}/run.json')
    m=base['model']
    if len(paths)!=12 or canonical_hash(manifest)!=base['manifest_sha256'] or digest(checkpoint/'config.json')!=m['config_sha256']:
        raise ValueError('Input or checkpoint mismatch')
    meta=dict(model=m,decoding=base['decoding'],manifest=canonical_hash(manifest),prompt=PROMPT,
              script=digest(Path(__file__)),torch=torch.__version__,transformers=transformers.__version__)
    dest=out/key
    if (dest/'meta.json').exists() and read(dest/'meta.json')!=meta:
        raise ValueError('Changed settings. Keep previous outputs separate.')
    save(dest/'meta.json',meta)
    loaded=None
    for arm in ('compact','zoom'):
        for n,(iid,path) in enumerate(paths.items(),1):
            target=dest/arm/(iid+'.json')
            if target.exists():
                if read(target)['item_id']!=iid: raise ValueError(target)
                continue
            if loaded is None:
                loaded=load_model(checkpoint,m['quantization'])
            proc,model,config=loaded
            with Image.open(path) as src:
                images,rects=views(src.convert('RGB'),arm=='zoom')
            print(key,arm,n,'/ 12',iid,flush=True)
            ans=generate(proc,model,config['model_type']=='gemma4',images,base['decoding'])
            save(target,dict(ans,item_id=iid,input_sha256=digest(path),rectangles=rects))
    print('Finished',key)


def interpret(i,p,old):
    text=p.get('output_text') or ''
    state={};pred=[];errors=[]
    if p.get('status')!='ok': return False,state,pred,[p.get('status')]
    clean=re.sub(r'^```(?:json)?\s*|\s*```$','',text.strip(),flags=re.I)
    try: obj=json.loads(clean)
    except ValueError: return False,state,pred,['invalid_json']
    if not isinstance(obj,dict):return False,state,pred,['not_object']
    if old:
        errors=check_format(i,p,load_schema('1.1-review'))['errors']
        t=obj.get('track1',{})
        state={k:t['relations'][k]['state'] for k in REL}
        pred=[e for e in _entries(t,'R1')[0] if valid_box(e.get('bbox_xyxy_norm'))]
    else:
        if clean!=text.strip():errors.append('code_fence')
        if set(obj)!=set(REL)|{'objects'}:errors.append('keys')
        state={k:obj[k] for k in REL if obj.get(k) in ('P','A','U')}
        if len(state)!=3:errors.append('states')
        objects=obj.get('objects')
        if not isinstance(objects,list):
            errors.append('objects');objects=[]
        if bool(objects)!=(state.get('R1')=='P'):errors.append('R1_inconsistent')
        for j,e in enumerate(objects):
            if not isinstance(e,dict) or set(e)!={'class','box'} or e.get('class') not in CLASSES or not valid_box(e.get('box')):
                errors.append('invalid_box_or_class');continue
            if state.get('R1')=='P':
                pred.append(dict(object_id=str(j),bbox_xyxy_norm=e['box'],**{'class':e['class']}))
    return not errors,state,pred,errors


def assess(r,p,old):
    i=r['item_id']
    if p['item_id']!=i or p['input_sha256']!=r['image_sha256']:raise ValueError(i)
    valid,state,pred,errors=interpret(i,p,old)
    gt=_entries(r,'R1')[0]
    pairs=match_boxes(pred,gt,.5,kind_key='class')['pairs']
    hits={m['reference_id'] for m in pairs}
    expected={k:r['relations'][k]['state'] for k in REL}
    return dict(item=i,valid=valid,errors=errors,state=state,expected=expected,
        correct={k:state.get(k)==expected[k] for k in REL},predicted=len(pred),pairs=pairs,
        objects=[dict(id=g['object_id'],group=category(g,'R1'),size=size_group(g),hit=g['object_id'] in hits) for g in gt])


def ratio(a,b):
    return f'{a}/{b}' if b else 'N/A'


def summarize(rows):
    objs=[o for r in rows for o in r['objects']]
    c={k:sum(r['correct'][k] for r in rows) for k in REL}
    tp=sum(o['hit'] for o in objs)
    values={'각 규격 통과':ratio(sum(r['valid'] for r in rows),len(rows)),
            '관계 3개 추출':ratio(sum(len(r['state'])==3 for r in rows),len(rows)),
            '관계값 정답':ratio(sum(c.values()),len(rows)*3),
            '규격 통과 건만 정답 인정':ratio(sum(sum(r['correct'].values()) for r in rows if r['valid']),len(rows)*3),
            **{k:ratio(v,len(rows)) for k,v in c.items()},
            'R3 실제 가림 검출':ratio(sum(r['correct']['R3'] and r['expected']['R3']=='P' for r in rows),sum(r['expected']['R3']=='P' for r in rows)),
            '객체 일치 / 검토안':ratio(tp,len(objs)),'객체 일치 / 유효 예측 박스':ratio(tp,sum(r['predicted'] for r in rows))}
    for k in ('small','medium','large','pedestrian','vehicle'):
        group=[o for o in objs if k in (o['group'],o['size'])]
        values[k]=ratio(sum(o['hit'] for o in group),len(group))
    return values


def score(root,out):
    src=root/'consensus_proposal.jsonl'
    if digest(src)!=PIN:raise ValueError('Reference changed')
    refs=[json.loads(s)['reference'] for s in src.read_text().splitlines()]
    lines=['# Track 1 후속 진단','',
        '같은 12장에 대한 사후 실험. 독립 Test와 구분. 상태 추출 실패는 오답에 포함. 항상 P는 29/36.',
        '기존과 간소화는 지시문·출력 범위가 함께 달라진다. 확대 효과는 간소화와 확대끼리 비교한다.',
        '객체는 R1 근거의 잠정 일치다. 같은 세부 분류, Box IoU 0.5 이상 일대일 대응. 미일치는 분류·위치·근거 오류를 포함한다.','']
    detail={}
    for key in 'ab':
        old=root/f'model/kakao_diag_{key}'
        arms={}
        for arm in ('original','compact','zoom'):
            folder=old/'predictions' if arm=='original' else out/key/arm
            arms[arm]=[assess(r,read(folder/(r['item_id']+'.json')),arm=='original') for r in refs]
        detail[key]=arms
        summaries=[summarize(rows) for rows in arms.values()]
        lines+=['## '+read(old/'run.json')['model']['model_id'],'','|항목|기존|간소화|간소화와 확대|','|---|---:|---:|---:|']
        for k in summaries[0]:
            lines.append('|'+k+'|'+'|'.join(s[k] for s in summaries)+'|')
        for arm,rows in arms.items():
            lines+=['',arm+' R2 응답 분포 '+str(dict(Counter(r['state'].get('R2','미추출') for r in rows)))]
        for a,b in [('original','compact'),('compact','zoom')]:
            good=bad=sg=sl=0
            for x,y in zip(arms[a],arms[b]):
                for k in REL:
                    good+=y['correct'][k] and not x['correct'][k]
                    bad+=x['correct'][k] and not y['correct'][k]
                for g,h in zip(x['objects'],y['objects']):
                    if g['size']=='small':
                        sg+=h['hit'] and not g['hit']
                        sl+=g['hit'] and not h['hit']
            lines+=['',f'{a} → {b} · 관계 개선 {good}, 악화 {bad} · 작은 객체 추가 일치 {sg}, 기존 일치 상실 {sl}']
        lines+=['']
    save(out/'details.json',detail)
    (out/'summary.md').write_text('\n'.join(lines),encoding='utf8')
    dest=root/'Track1_Followup.zip'
    with zipfile.ZipFile(dest.with_suffix('.tmp'),'w',zipfile.ZIP_DEFLATED) as z:
        for p in [out/'summary.md',out/'details.json']+[out/k/'meta.json' for k in 'ab']+[out/k/arm/(r['item_id']+'.json') for k in 'ab' for arm in ('compact','zoom') for r in refs]:
            z.write(p,p.relative_to(out))
    dest.with_suffix('.tmp').replace(dest)
    print('\n'.join(lines));print(dest)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('action',choices=['a','b','score'])
    p.add_argument('checkpoint',type=Path,nargs='?')
    a=p.parse_args();out=a.root/'track1_followup'
    if a.action=='score':score(a.root,out)
    else:run(a.root,out,a.action,a.checkpoint)
