"""Offline paired Track 2 extension. Source data and model outputs stay on EC2.
Run with the infer venv. Run 'start' twice to resume after an interruption.
Only infer on the human-reviewed splits. Never pool transfer scores with dev.
"""
import argparse, ast, csv, fcntl, hashlib, json, math, os, re, shlex, subprocess, sys, time
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
ROOT = Path('/data/aihub_71784/final_1210')
V = Path('/data/aihub_597/2.Validation')
RUNS = ROOT / 'validation_v2'
CK = {'gemma4': Path('/data/models/gemma-4-E4B-it'),
      'gemma3': Path('/home/ubuntu/team1-model-1210-tools/models/gemma-3-4b-it/093f9f388b31de276ce2de164bdc2081324b9767')}
ARMS = ('single', '3', '5', 'history')
MODELS = ('gemma4','gemma3')
BASE = Path.home() / 'dsik-t2-1217'
P = Path(__file__).resolve()
os.umask(0o077)
for k in ['HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE']:
    os.environ[k]='1'

def require(ok, message):
    if not ok: raise ValueError(message)

def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def save(p,d):
    p.parent.mkdir(parents=True,exist_ok=True)
    q=p.with_suffix('.tmp')
    q.write_text(json.dumps(d,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n')
    q.replace(p)

def prompts():
    # Extract the exact two prompt constants without importing the photo pipeline.
    src=ast.parse((HERE/'benchmark_expand/improve_video.py').read_text())
    nodes={n.targets[0].id:n.value for n in src.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)}
    common=ast.literal_eval(nodes['COMMON'])
    v=nodes['BOX']
    require(isinstance(v,ast.BinOp) and isinstance(v.op,ast.Add) and v.left.id=='COMMON','prompt change')
    return common,common+ast.literal_eval(v.right)

COMMON,BOX=prompts()

def sample(seq,arm):
    if arm=='single':return seq[-1:]
    if arm=='history':return seq
    n=int(arm)
    if len(seq)<=n:return seq
    return [seq[round(i*(len(seq)-1)/(n-1))] for i in range(n)]

def unique(pairs):
    d=dict(pairs)
    require(len(d)==len(pairs),'duplicate keys')
    return d

def decode(raw,task,t,normalize=True):
    try:
        if task=='box' and normalize:
            m=re.fullmatch(r'\s*'+'```'+r'(?:json)?\s*(.*?)\s*'+'```'+r'\s*',raw,flags=re.S|re.I)
            if m:raw=m[1]
        v=json.loads(raw,object_pairs_hook=unique)
        if task=='select':
            z=v['target_id']
            return z if set(v)=={'target_id'} and type(z)==int and z in t['candidate_ids'] else None
        if normalize and isinstance(v,list) and len(v)==1:v=v[0]
        if set(v)-({'box_2d','label'} if normalize else {'box_2d'}):return None
        a=v['box_2d']
        if not isinstance(a,list) or len(a)!=4 or any(type(z)!=int or not 0<=z<=1000 for z in a):return None
        y,x,b,r=a
        if r>x and b>y:
            return [x*t['width']/1000,y*t['height']/1000,r*t['width']/1000,b*t['height']/1000]
    except (ValueError,TypeError,KeyError,IndexError):
        pass
    return None

def iou(a,b):
    if a is None:return 0.
    area=lambda z:(z[2]-z[0])*(z[3]-z[1])
    inter=math.prod(max(0,min(a[k+2],b[k+2])-max(a[k],b[k])) for k in (0,1))
    return inter/(area(a)+area(b)-inter)

def records(extra=None):
    folders=[('dev',ROOT/'track2_expansion/reviewed20',20,8,V),
             ('transfer',RUNS/'new_video',12,5,V)] if not extra else [('extension',extra,None,None,extra)]
    ids=set(); seen=set(); clips={}; entries=[]
    for split,d,ns,nc,base in folders:
        inp=read(d/'input_all.json')['items']
        if split=='dev':
            rr=[json.loads(l) for l in (d/'store/track2/references.jsonl').read_text().splitlines() if l.strip()]
        else:rr=read(d/'refs.json')
        refs={r['item_id']:r for r in rr}
        require(len(refs)==len(rr)==len(inp)>0 and set(refs)=={t['item_id'] for t in inp},'reference coverage '+split)
        if ns:require(len(inp)==ns and len({t['clip_id'] for t in inp})==nc,'unexpected original split '+split)
        for t in inp:
            i=t['item_id'];r=refs[i];clip=t['clip_id'];f=t['decision_frame_index']
            require(i not in ids and re.fullmatch(r'[\w.-]+',i) and i not in {'.','..'},'item id')
            ids.add(i)
            require((clip,f) not in seen and type(f)==int and f>=0,'duplicate frame')
            seen.add((clip,f))
            fp=(base/t['video_relpath']).resolve()
            require(fp.is_relative_to(base.resolve()) and fp.is_file(),'missing video '+str(fp))
            if clip not in clips:clips[clip]=(split,fp,sha(fp))
            require(clips[clip][:2]==(split,fp),'overlap across splits')
            dt=r['event_time_s']-t['decision_time_s']
            require(0<dt<=2.00001 and len(r['target_candidate_ids'])==1,'event/target '+i)
            target=r['target_candidate_ids'][0]
            candidates={z['candidate_id']:z['bbox_xyxy_px'] for z in t['candidates']}
            require(target in candidates and candidates[target]==r['target_box_xyxy_px'],'truth not in candidates '+i)
            entries.append((split,base,t,r,clips[clip][2]))
    require(len(clips)==len({v[2] for v in clips.values()}),'duplicate video hash')
    return entries

def frames(row):
    from ai_model.track2 import run_track2_v2 as runner
    split,base,t,r,digest=row
    seq,marked,_,audit=runner.prepare_item(t,base,'history')
    require(audit['video_sha256']==digest and seq[-1][0]==t['decision_frame_index'],'frame mismatch')
    require(all(0<=ts<=t['decision_time_s']+.00001 and ts<r['event_time_s'] for _,ts,_ in seq),'future frame')
    return seq,marked

def check(rows,out):
    by=Counter();unique_calls=0
    for row in rows:
        seq,marked=frames(row)
        by[row[0]]+=1
        unique_calls+=len({tuple(z[0] for z in sample(seq,a)) for a in ARMS})*2*len(MODELS)
    meta=dict(script=sha(P),runner=sha(HERE/'ai_model/track2/run_track2_v2.py'),
        inputs=hashlib.sha256(json.dumps([(s,t,r,h) for s,base,t,r,h in rows],sort_keys=True).encode()).hexdigest(),
        models={m:sha(ck/'config.json') for m,ck in CK.items()},arms=list(ARMS),prompts=[COMMON,BOX],
        counts=dict(by),unique_calls=unique_calls)
    if (out/'protocol.json').exists():
        require(meta==read(out/'protocol.json'),'protocol changed; use a fresh output directory')
    else:save(out/'protocol.json',meta)
    print('CHECK',dict(by),'영상',len({r[2]['clip_id'] for r in rows}),'시점',len(rows),'복수 후보',sum(len(r[2]['candidate_ids'])>1 for r in rows))
    print('2 models x 4 input conditions x 2 tasks =',len(rows)*16,'responses; distinct inference jobs',unique_calls,flush=True)
    return meta

def gpu_free():
    q=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True)
    require(not q.strip(),'GPU 사용 중. 기존 작업은 그대로 두고 중단')
    free=int(subprocess.check_output(['nvidia-smi','-i','0','--query-gpu=memory.free','--format=csv,noheader,nounits'],text=True).strip())
    require(free>=12000,'GPU memory low')

def engine(m):
    from ai_model.track2 import run_track2_v2 as api
    from transformers import AutoProcessor,AutoModelForImageTextToText,BitsAndBytesConfig,set_seed
    import torch
    if m=='gemma4':
        model,proc=api.load_model(CK[m])
        return lambda imgs,q:api.infer(model,proc,imgs,q)
    model=AutoModelForImageTextToText.from_pretrained(CK[m],local_files_only=True,trust_remote_code=False,
        device_map={'':'cuda:0'},dtype=torch.bfloat16,quantization_config=BitsAndBytesConfig(
        load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.bfloat16)).eval()
    proc=AutoProcessor.from_pretrained(CK[m],local_files_only=True,trust_remote_code=False)
    def generate(images,prompt):
        content=[{'type':'image'} for _ in images]+[{'type':'text','text':prompt}]
        s=proc.apply_chat_template([{'role':'user','content':content}],tokenize=False,add_generation_prompt=True)
        inputs=proc(text=s,images=images,return_tensors='pt').to(model.device)
        for k,v in inputs.items():
            if torch.is_floating_point(v):inputs[k]=v.to(torch.bfloat16)
        set_seed(42)
        with torch.inference_mode():
            ids=model.generate(**inputs,max_new_tokens=128,do_sample=False)
        return proc.decode(ids[0,inputs['input_ids'].shape[-1]:],skip_special_tokens=True)
    return generate

def run(rows,out,m):
    infer=None; tic=time.monotonic();counts=Counter()
    for j,row in enumerate(rows,1):
        split,base,t,r,h=row
        i=t['item_id']; seq,marked=frames(row)
        used={}
        for arm in ARMS:
            sub=sample(seq,arm);idx=[z[0] for z in sub]
            for task in ('select','box'):
                q=BOX if task=='box' else COMMON+'마지막 화면의 후보 '+str(t['candidate_ids'])+' 중 하나를 {"target_id":정수} 형식으로 답한다.'
                run_meta=dict(item=i,model=m,task=task,sha256=h,indices=idx,prompt=q)
                f=out/m/i/arm/(task+'.json')
                key=(tuple(idx),task)
                if f.exists():
                    v=read(f);require(v['meta']==run_meta,'incomplete restore '+i)
                else:
                    if key in used:
                        v=dict(meta=run_meta,raw=used[key][0],origin='same_frames:'+used[key][1])
                    else:
                        if infer is None:
                            gpu_free()
                            print('LOADING',m,flush=True)
                            infer=engine(m)
                        images=[z[2] for z in sub[:-1]]+[marked if task=='select' else sub[-1][2]]
                        raw=infer(images,q)
                        v=dict(meta=run_meta,raw=raw,origin='new')
                    save(f,v)
                if key in used: require(v['raw']==used[key][0],'identical input mismatch')
                else:used[key]=(v['raw'],arm)
                counts[v['origin'].split(':')[0]]+=1
        seconds=time.monotonic()-tic
        print('RUN',m,f'{j}/{len(rows)}',dict(counts),f'remaining ~{seconds*(len(rows)-j)/j/60:.1f} min',flush=True)

def metric(rr):
    groups=defaultdict(list)
    for r in rr:groups[r['clip']].append(r)
    result=dict(n=len(rr),incidents=len(groups))
    for k in ('select','loc50','joint','iou','raw_loc50','box_valid','select_valid','bottom','area','random'):
        result[k]=mean(r[k] for r in rr)
        result[k+'_incident']=mean(mean(r[k] for r in g) for g in groups.values())
    return result

def score(rows,out,models=MODELS):
    results=[];origins=Counter()
    for split,base,t,r,h in rows:
        i=t['item_id'];target,=r['target_candidate_ids']
        gap=round(r['event_time_s']-t['decision_time_s'],5)
        def baseline(fn):
            z={c['candidate_id']:fn(c['bbox_xyxy_px']) for c in t['candidates']}
            return int(z[target]==max(z.values()))/list(z.values()).count(max(z.values()))
        for m in models:
            for a in ARMS:
                def get(task):
                    v=read(out/m/i/a/(task+'.json'))
                    z=v['meta']
                    require((z['item'],z['sha256'],z['task'],z['model'])==(i,h,task,m),'invalid run')
                    require(max(z['indices'])==t['decision_frame_index'],'future')
                    origins[v['origin'].split(':')[0]]+=1
                    return v['raw']
                se=decode(get('select'),'select',t);raw=get('box')
                b=decode(raw,'box',t);u=iou(b,r['target_box_xyxy_px'])
                results.append(dict(split=split,clip=t['clip_id'],item=i,model=m,arm=a,seconds=gap,
                    people=len(t['candidate_ids']),select=int(se==target),loc50=int(u>=.5),joint=int(se==target and u>=.5),
                    iou=u,raw_loc50=int(iou(decode(raw,'box',t,False),r['target_box_xyxy_px'])>=.5),
                    select_valid=int(se is not None),box_valid=int(b is not None),random=1/len(t['candidate_ids']),
                    bottom=baseline(lambda x:x[3]),area=baseline(lambda x:(x[2]-x[0])*(x[3]-x[1]))))
    with (out/'detail.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,list(results[0]));w.writeheader();w.writerows(results)
    summary=[]
    for split in sorted({r['split'] for r in results}):
        for m in models:
            for a in ARMS:
                rows1=[r for r in results if (r['split'],r['model'],r['arm'])==(split,m,a)]
                subsets=[('all',rows1),('multiple',[r for r in rows1 if r['people']>1]),
                    ('bottom_not_perfect',[r for r in rows1 if r['bottom']<1])]
                for k in range(4):
                    subsets.append((f'({k/2},{(k+1)/2}]s',[r for r in rows1 if k/2<r['seconds']<=(k+1)/2]))
                for name,sub in subsets:
                    if not sub:continue
                    d=metric(sub)
                    summary.append(dict(split=split,model=m,arm=a,subset=name,**d))
                    if name=='all':
                        print(f"{split:10} {m:6} {a:7} N={len(sub):3} 선택 {d['select']:.1%} 위치 {d['loc50']:.1%} 둘다 {d['joint']:.1%} IoU {d['iou']:.3f}")
    save(out/'summary.json',dict(origins=dict(origins),incidents=len({r['clip'] for r in results}),
        times=len(rows),task_responses=len(results)*2,summary=summary))
    print('COMPLETE',out/'summary.json','개별 시점',len(rows),'조건별 응답',len(results)*2,dict(origins))
    print('동일 시점 반복 및 입력이 같은 조건은 새로운 사고로 합산하지 않음.')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['check','start','batch','worker','score','status'])
    p.add_argument('--extra',type=Path,help='Separate reviewed extension folder')
    p.add_argument('--out',type=Path)
    p.add_argument('--model',choices=MODELS)
    a=p.parse_args()
    out=(a.out or (BASE/('extension' if a.extra else 'paired'))).resolve()
    out.mkdir(parents=True,exist_ok=True)
    if a.action=='status':
        print((out/'progress.log').read_text()[-2000:] if (out/'progress.log').is_file() else 'no log')
        return
    rows=records(a.extra)
    if a.action=='worker':
        require(a.model is not None,'worker model')
        check(rows,out)
        run(rows,out,a.model);return
    if a.action=='score':score(rows,out);return
    cmd=[sys.executable,'-u',str(P)]
    tail=['--out',str(out)]+(['--extra',str(a.extra.resolve())] if a.extra else [])
    if a.action=='start':
        name='dsikt2_'+hashlib.sha256(str(out).encode()).hexdigest()[:8]
        if subprocess.run(['tmux','has-session','-t',name],capture_output=True).returncode==0:
            print('이미 진행 중',name);return
        gpu_free()
        check(rows,out)
        line=shlex.join(cmd+['batch']+tail)+' >> '+shlex.quote(str(out/'progress.log'))+' 2>&1'
        subprocess.run(['tmux','new-session','-d','-s',name,line],check=True)
        print('tmux',name,'\ntail -f',out/'progress.log','\n재개',shlex.join(cmd+['start']+tail))
        return
    lock=(BASE if BASE.exists() else out)/'device.lock'
    with lock.open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        check(rows,out)
        if a.action=='check':return
        for m in MODELS:
            subprocess.run(cmd+['worker','--model',m]+tail,check=True)
        score(rows,out)

if __name__=='__main__':main()
