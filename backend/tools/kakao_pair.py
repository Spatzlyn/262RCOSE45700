"""Run the selected Dev configuration or report paired frozen Test errors."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from backend.tools.final_track1 import validate_run, read, store, VERSION
from backend.scorer.v11.instances import score_item, summarize

SELECTED = "cde2e3f4b41b3f3fd4ab2b6930c596e7ab4a33503557383a12cedfc24e5434c9"


def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, (dict, list)):
        for v in (x.values() if isinstance(x, dict) else x):
            yield from strings(v)


def selected(path):
    for s in strings(read(path)):
        if hashlib.sha256(s.encode()).hexdigest() == SELECTED:
            return s
    raise ValueError("Selected instruction missing or changed. Supply exact Dev text as JSON string.")


def launch(a):
    root = a.final
    choice = root/'model/track1_final_prompt_choice.json'
    selected(choice)
    prefix = 'kakao_diag' if a.diagnostic else 'kakao_test'
    manifest = root/('diagnostic_input.json' if a.diagnostic else 'test_manifest.json')
    if read(manifest)['scope'] != ('diagnostic' if a.diagnostic else 'test'):
        raise ValueError('Frozen Test required')
    jobs = []
    settings = []
    for key, folder in zip('ab', a.checkpoints):
        d = read(root/f'model/dev_{key}_selfcheck01/run.json')
        p, m, g = d['prompt'], d['model'], d['decoding']
        from backend.worker.worker import load_prompt
        meta = load_prompt('prompt_v11_a')[0]
        if (p['instance_instruction_sha256'] != SELECTED or
            any(p[k] != meta[k] for k in ('system_sha256','task_sha256')) or
            g.get('do_sample') is not False or m.get('adapter') or
            hashlib.sha256((folder/'config.json').read_bytes()).hexdigest() != m['config_sha256']):
            raise ValueError('Dev prompt, checkpoint config or generation mismatch')
        settings.append((p,g,m['quantization']))
        out = root/f'model/{prefix}_{key}'
        if out.exists() and a.execute:
            raise FileExistsError(out)
        jobs.append([sys.executable,'-m','ai_model.track1.run_final_comparison',
                     '--selected-choice',str(choice),'--manifest',str(manifest),
                     '--images-root',str(root.parent/'images'),'--model-dir',str(folder),
                     '--model-id',m['model_id'],'--revision',m['revision'],'--quantization',m['quantization'],
                     '--seed',str(g['seed']),'--max-new-tokens',str(g['max_new_tokens']),
                     '--timeout',str(g['timeout_s']),'--run-id',prefix+'_'+key,'--out',str(out)])
    if settings[0] != settings[1]:
        raise ValueError('Different Dev settings')
    for cmd in jobs:
        subprocess.run(cmd+['--check-only'],check=True)
    if a.execute:
        for cmd in jobs:
            subprocess.run(cmd,check=True)


def ratio(x,n):
    return f'{x}/{n} ({100*x/n:.1f}%)' if n else 'N/A'


def metrics(items):
    s = summarize(items)
    valid = [i for i in items if i['prediction_status']=='valid']
    rows = {'최초 응답 유효':ratio(len(valid),len(items)),
            '상태 정답':ratio(s['state_correct'],s['state_n']),
            '종합점수':round(s['composite_score'],2) if s['composite_score'] is not None else 'N/A '+str(s['composite_blockers'])}
    for k,r in s['relations'].items():
        rows[k+' 상태']=ratio(r['state_correct'],r['state_n'])
        rows[k+' 일치 / 누락 / 과검출']=f"{r['tp']} / {r['fn']} / {r['fp']}"
    for field in ('category','size','proximity'):
        groups=set(s['relations']['R1']['by_'+field])
        if field=='category':
            groups.update(['pedestrian','vehicle'])
        for name in sorted(groups):
            def counts(pool):
                return Counter(e['status'] for i in pool for e in i['relations']['R1']['instances']
                               if e[field]==name and e['status']!='FP')
            c,v=counts(items),counts(valid)
            rows[f'R1 {field} {name} 재현율']=ratio(c['TP'],c['TP']+c['FN'])
            rows[f'↳ 누락 중 응답 실패 / 유효 응답 내 미일치']=f"{c['FN']-v['FN']} / {v['FN']}"
    return rows


def report(a):
    runs=[validate_run(d) for d in a.dirs]
    (_,x,ids,_),(_,y,ids2,_)=runs
    if (ids!=ids2 or x['data_version']['scope']!='test' or
        any(x[k]!=y[k] for k in ('data_version','prompt','decoding')) or
        x['model']['quantization']!=y['model']['quantization'] or
        x['model']['model_id']==y['model']['model_id'] or
        x['prompt'].get('instance_instruction_sha256')!=SELECTED):
        raise ValueError('Need different models, identical frozen Test and selected settings')
    refs=store.references(VERSION)
    pair=[[score_item(i,p[i],refs[i]) for i in ids] for _,_,_,p in runs]
    m,n=map(metrics,pair)
    states=[r['state_expected'] for i in pair[0] for r in i['relations'].values() if r['state_match'] is not None]
    lines=['# 동일 Test 모델 비교','',f"A {x['model']['model_id']} / B {y['model']['model_id']}",
           '', '모든 관계에 P를 답한 상태 기준선 '+ratio(states.count('P'),len(states)),
           '','| 항목 | A | B |','|---|---:|---:|']
    lines.extend(f'| {k} | {v} | {n[k]} |' for k,v in m.items())
    lines+=['','전체 요청 기준. 유효 응답 내 미일치에는 위치·분류·근거 연결 오류도 포함. unknown은 거리 미확인.',
            '','## 같은 장면에서 달라진 판단과 근거','']
    for left,right in zip(*pair):
        diffs=[]
        for rel,r in left['relations'].items():
            t=right['relations'][rel]
            if r['state_match']!=t['state_match']:
                diffs.append(f"{rel} 정답 {r['state_expected']} / A {r['state_predicted']} / B {t['state_predicted']}")
            def matched(row):
                return {json.dumps(e['reference'],sort_keys=True,ensure_ascii=False):e for e in row['instances'] if e['status']!='FP'}
            b=matched(t)
            for k,e in matched(r).items():
                if e['status']!=b[k]['status']:
                    diffs.append(f"{rel} {e['category']} {e['size']} A {e['status']} / B {b[k]['status']} · {k}")
        if diffs:
            lines+=["### "+left['item_id'],f"응답 A {left['prediction_status']} / B {right['prediction_status']}",'']+['- '+v for v in diffs]+['']
    a.out.mkdir(parents=True,exist_ok=False)
    (a.out/'comparison.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    (a.out/'details.json').write_text(json.dumps(dict(metadata=[x,y],items=pair),ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    sp=p.add_subparsers(required=True)
    q=sp.add_parser('run')
    q.add_argument('final',type=Path)
    q.add_argument('checkpoints',nargs=2,type=Path)
    q.add_argument('--execute',action='store_true')
    q.add_argument('--diagnostic',action='store_true')
    q.set_defaults(fn=launch)
    q=sp.add_parser('report')
    q.add_argument('dirs',nargs=2,type=Path)
    q.add_argument('out',type=Path)
    q.set_defaults(fn=report)
    a=p.parse_args()
    a.fn(a)
