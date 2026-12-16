"""Supplemental full-archive DSIK diagnostic, not the team's R1/R2/R3 or collision benchmark.
Run python3 dsik_10k.py start [--model b] after dsik_inventory.py. No internet/model download.
The same six-way response is scored at nested levels. No independent yes/no prompt is used.
"""
import argparse
from collections import Counter, defaultdict
import csv
import fcntl
import io
import json
import math
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import time

import dsik_inventory as inv
from dsik_inventory import COUNTS, SIDES, ROOT, OUT, rate, js, load, check, freeze, digest

F=ROOT/'final_1210'
PY=Path('/home/ubuntu/infer/.venv/bin/python')
CK={'a':Path('/data/models/gemma-4-E4B-it'),
    'b':Path('/home/ubuntu/team1-model-1210-tools/models/gemma-3-4b-it/093f9f388b31de276ce2de164bdc2081324b9767')}
PROMPT="""한국 생활도로의 전방 사진 한 장이다. 화면에 보이는 보행자 전체를 살펴본다.
표지판이나 광고 속 그림, 차량 탑승자는 제외하고 멀리 있는 작은 보행자도 포함한다.
각 보행자를 감싸는 사각형의 가로 중심이 화면의 가운데 선보다 왼쪽이면 왼쪽, 그 외는 오른쪽이다.
사진에 맞는 번호 하나만 고른다.
0 보행자가 없다
1 보행자가 한 명이고 왼쪽에 있다
2 보행자가 한 명이고 오른쪽에 있다
3 보행자가 두 명 이상이고 모두 왼쪽에 있다
4 보행자가 두 명 이상이고 모두 오른쪽에 있다
5 보행자가 두 명 이상이고 왼쪽과 오른쪽에 모두 있다
설명 없이 숫자 하나만 답한다."""
def gpu_free():
    p=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True)
    check(not p.strip(),'GPU 사용 중. 다른 작업을 종료하지 않고 중단합니다.')
    free=int(subprocess.check_output(['nvidia-smi','-i','0','--query-gpu=memory.free','--format=csv,noheader,nounits'],text=True).strip())
    check(free>=12000,'GPU 메모리 여유 부족')

def model_spec(key):
    ck=CK[key]
    m=load(F/'model'/('kakao_diag_'+key)/'run.json')['model']
    check(digest((ck/'config.json').read_bytes())==m['config_sha256'],'기존 체크포인트와 다름')
    check(m['quantization']=='nf4','NF4 설정 확인 필요')
    return ck,m

def load_local(ck):
    import torch
    from transformers import AutoProcessor, AutoModelForImageTextToText, BitsAndBytesConfig, set_seed
    set_seed(1216)
    check(torch.cuda.is_available(),'CUDA 미확인')
    proc=AutoProcessor.from_pretrained(ck,local_files_only=True,trust_remote_code=False)
    kwargs=dict(dtype=torch.bfloat16,device_map={'':'cuda:0'},local_files_only=True,trust_remote_code=False,
        quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',
        bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.bfloat16))
    gemma4=load(ck/'config.json').get('model_type')=='gemma4'
    cls=AutoModelForImageTextToText
    if gemma4:
        from transformers import Gemma4ForConditionalGeneration
        cls=Gemma4ForConditionalGeneration
        proc.image_seq_length=280
        proc.image_processor.max_soft_tokens=280
        proc.image_processor.image_seq_length=280
        kwargs['attn_implementation']={'text_config':'sdpa','vision_config':'sdpa','audio_config':'eager'}
    net=cls.from_pretrained(ck,**kwargs).eval()
    msg=[{'role':'user','content':[{'type':'image'},{'type':'text','text':PROMPT}]}]
    rendered=proc.apply_chat_template(msg,tokenize=False,add_generation_prompt=True,
                                     **({'enable_thinking':False} if gemma4 else {}))
    codes=[proc.tokenizer.encode(str(x),add_special_tokens=False) for x in range(6)]
    check(all(len(x)==1 for x in codes) and len({x[0] for x in codes})==6,'선택지가 단일 토큰이 아님')
    indices=[x[0] for x in codes]
    def choose(rgb):
        data=proc(text=rendered,images=rgb,return_tensors='pt',
                  **({'images_kwargs':{'max_soft_tokens':280}} if gemma4 else {}))
        inp={k:(v.to('cuda:0',dtype=torch.bfloat16) if v.is_floating_point() else v.to('cuda:0')) for k,v in data.items()}
        with torch.inference_mode():
            z=net.generate(**inp,max_new_tokens=1,do_sample=False,return_dict_in_generate=True,output_scores=True)
        # First token scores restricted to the six digit tokens, no label or path in input.
        logits=z.scores[0][0].float()
        vals=logits[indices].tolist()
        check(all(math.isfinite(x) for x in vals),'선택지 점수 오류')
        raw=int(logits.argmax().item())
        return dict(pred=max(range(6),key=vals.__getitem__),scores=vals,top_digit=indices.index(raw) if raw in indices else None)
    return choose

def picture(row,root=ROOT):
    from PIL import Image
    f=root/'images'/row['path']
    check((f.stat().st_size,f.stat().st_mtime_ns)==(row['size'],row['mtime_ns']),'사진 변경 '+row['path'])
    raw=f.read_bytes()
    sha=digest(raw)
    check(not row['image_sha256'] or row['image_sha256']==sha,'원본 해시 불일치 '+row['path'])
    with Image.open(io.BytesIO(raw)) as im:
        return im.convert('RGB'),sha

def evaluate(pairs):
    # Each pair is one verified photo. Invalid/missing responses never count as correct.
    def stat(test,subset=lambda g,p:True):
        rows=[(g,p) for g,p in pairs if subset(g,p)]
        return [sum(bool(test(g,p)) for g,p in rows),len(rows)]
    return {
        '보행자 유무 정답':stat(lambda g,p:p is not None and (g>0)==(p>0)),
        '인원 구간 정답 (0명, 1명, 2명 이상)':stat(lambda g,p:p is not None and COUNTS[g]==COUNTS[p]),
        '보행자가 있는 화면 방향 정답 (없음, 왼쪽, 오른쪽, 양쪽)':stat(lambda g,p:p is not None and SIDES[g]==SIDES[p]),
        '인원 구간과 화면 방향 모두 정답':stat(lambda g,p:g==p),
        '보행자 있음으로 맞혔으나 인원 구간 또는 방향이 틀린 사진':stat(lambda g,p:g!=p,lambda g,p:g>0 and p is not None and p>0),
        '실제로 2명 이상인데 1명으로 응답':stat(lambda g,p:p in (1,2),lambda g,p:g in (3,4,5)),
        '양쪽에 보행자가 있는데 한쪽에만 있다고 응답':stat(lambda g,p:p in (1,2,3,4),lambda g,p:g==5),
        '보행자가 있는데 없다고 응답':stat(lambda g,p:p==0,lambda g,p:g>0),
        '보행자가 없는데 있다고 응답':stat(lambda g,p:p is not None and p>0,lambda g,p:g==0),
        '항상 보행자 있음으로 답하는 기준선':stat(lambda g,p:g>0),
    }

def report(data,run):
    files=run/'predictions'
    paired=[]
    groups=defaultdict(list)
    rec=defaultdict(list)
    counts=Counter()
    unique=set()
    table=[]
    for i,r in enumerate(data):
        f=files/f'{i:05}.json'
        if not f.exists(): continue
        a=load(f)
        check(a['path']==r['path'] and a['pred'] in range(6),'응답 파일 불일치')
        unique.add(a['sha'])
        counts['inferred']+=1
        counts['top_digit']+=int(a['top_digit'] is not None)
        p=a['pred']
        g=r.get('gt') if not r.get('crowd') else None
        table.append((r['path'],r['pool'],r.get('recording',''),a['sha'],g,p,r.get('error','')))
        if g is None: continue
        paired.append((g,p))
        groups[r['pool']].append((g,p))
        if r.get('recording'): rec[r['recording']].append((g,p))
        if g: groups['small_present' if r['small'] else 'no_small_present'].append((g,p))
    n=counts['inferred']
    print(f'추론 {n:,}/{len(data):,}장 / 이미지 해시 {len(unique):,}개 / 채점 {len(paired):,}장 / 정답 미확정 {n-len(paired):,}장')
    if n!=len(data):
        print('진행 중. 같은 명령으로 이어서 실행 가능. 완료 전에는 결과를 집계하지 않음.')
        return
    check(paired,'채점 가능 사진 없음')
    scores=evaluate(paired)
    for title,(a,b) in scores.items(): print(title,rate(a,b))
    print('6개 숫자 중 최고 점수 선택. 전체 어휘에서도 첫 토큰이 해당 숫자인 비율',rate(counts['top_digit'],n))
    print('같은 답변을 여러 기준으로 채점한 보조 실험. 실제 주행 위험이나 공간 관계 판정 성능과 다름.')
    matrix=[[0]*6 for _ in range(6)]
    for g,p in paired: matrix[g][p]+=1
    mean={}
    if rec:
        for field in list(scores)[:4]:
            values=[evaluate(x)[field] for x in rec.values()]
            mean[field]=sum(a/b for a,b in values)/len(values)
    s=dict(photos=n,unique_images=len(unique),scored=len(paired),recordings=len(rec),scores=scores,
           recording_mean=mean,by_subset={k:evaluate(v) for k,v in groups.items()},
           top_digit=counts['top_digit'],confusion_truth_by_prediction=matrix,classes=inv.CLASSES)
    buf=io.StringIO()
    writer=csv.writer(buf)
    writer.writerow(['path','subset','recording','image_sha256','reference','prediction','label_error'])
    writer.writerows(table)
    freeze(run/'details.csv',buf.getvalue().encode('utf-8-sig'))
    freeze(run/'summary.json',(json.dumps(s,ensure_ascii=False,indent=2)+'\n').encode())
    print('COMPLETE',run/'summary.json')
    return s

def infer(data,run,choose,root=ROOT,limit=None):
    paths=run/'predictions'
    paths.mkdir(parents=True,exist_ok=True)
    order=sorted(range(len(data)),key=lambda i:digest(('dsik-1216/'+data[i]['path']).encode()))
    todo=[]
    for i in order:
        f=paths/f'{i:05}.json'
        if not f.exists():
            todo.append(i)
        else:
            a=load(f)
            check(a['path']==data[i]['path'] and a['pred'] in range(6),'캐시 불일치')
    print('기존 완료',len(data)-len(todo),'남은 사진',len(todo),flush=True)
    start=time.monotonic()
    for j,i in enumerate(todo,1):
        if limit is not None and j>limit: break
        r=data[i]
        im,sha=picture(r,root)
        try: a=choose(im)
        finally: im.close()
        a.update(sha=sha,path=r['path'])
        freeze(paths/f'{i:05}.json',(js(a)+'\n').encode())
        if j in (1,10,50) or j%100==0 or j==len(todo):
            elapsed=time.monotonic()-start
            print(f'RUN {len(data)-len(todo)+j}/{len(data)} | {elapsed/j:.3f} s/image | remaining ~{elapsed*(len(todo)-j)/j/60:.1f} min',flush=True)

def env():
    e=os.environ.copy()
    extra=F/'extra_packages_path.txt'
    e['PYTHONPATH']=os.pathsep.join(x for x in (str(Path(__file__).resolve().parent),
        extra.read_text().strip() if extra.is_file() else '',e.get('PYTHONPATH','')) if x)
    e.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONUNBUFFERED='1',HF_HUB_DISABLE_TELEMETRY='1')
    return e

def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['start','worker','status','pilot'])
    parser.add_argument('--model',choices=['a','b'],default='a',help='a = Gemma 4 E4B, b = Gemma 3 4B')
    args=parser.parse_args()
    index=OUT/'index.jsonl'
    if not index.is_file():
        if args.mode=='status': raise FileNotFoundError(index)
        inv.prepare()
    data=inv.lines(index)
    check(len(data)==len({r['path'] for r in data})==10034,'전방 사진 10,034장 확인 필요')
    for r in data:
        path=Path(r['path'])
        check(len(path.parts)==2 and path.parts[0] in ('K','V') and path.name.endswith('_F.png'),'입력 경로 오류')
    run=OUT/('gemma4' if args.model=='a' else 'gemma3')
    if args.mode=='status':
        report(data,run)
        return
    script=Path(__file__).resolve()
    ck,m=model_spec(args.model)
    print(m['model_id'],len(data),'photos, 1 forward pass per photo, no network',flush=True)
    run.mkdir(parents=True,exist_ok=True)
    if (run/'summary.json').is_file():
        report(data,run)
        return
    check(PY.is_file(),'기존 Python 환경 없음')
    if args.mode=='start':
        check(shutil.which('tmux'),'tmux 없음. worker 모드를 포그라운드로 실행하세요.')
        session='dsik10k_'+args.model
        log=run/'progress.log'
        if subprocess.run(['tmux','has-session','-t','='+session],capture_output=True).returncode==0:
            print('실행 중',session)
        else:
            gpu_free()
            cmd=shlex.join([str(PY),'-u',str(script),'worker','--model',args.model])
            entry=('umask 077; exec '+cmd+' >> '+shlex.quote(str(log))+' 2>&1')
            subprocess.run(['tmux','new-session','-d','-s',session,'-c',str(script.parent),entry],check=True)
            print('tmux',session)
            time.sleep(2)
        if log.is_file():
            print('\n'.join(log.read_text(errors='replace').splitlines()[-5:]))
        print('tail -f',log)
        print('python3',script,'status --model',args.model)
        return
    if os.environ.get('DSIK_OFFLINE_PYTHON')!='1':
        e=env()
        e['DSIK_OFFLINE_PYTHON']='1'
        os.execve(str(PY),[str(PY),'-u',str(script),args.mode,'--model',args.model],e)
    with (F/'validation_v2/.gpu.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        gpu_free()
        import torch,transformers
        spec=dict(model=m,manifest=digest(index.read_bytes()),prompt=PROMPT,classes=inv.CLASSES,
                  rule='argmax on 6 digit tokens at first generation step',
                  quantization='nf4',torch=str(torch.__version__),transformers=transformers.__version__,
                  code=digest(script.read_bytes()),inventory_code=digest(Path(inv.__file__).read_bytes()))
        freeze(run/'protocol.json',(js(spec)+'\n').encode())
        print('LOADING',m['model_id'],flush=True)
        choose=load_local(ck)
        infer(data,run,choose,limit=20 if args.mode=='pilot' else None)
    report(data,run)

if __name__=='__main__':
    main()
