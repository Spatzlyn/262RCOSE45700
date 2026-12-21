"""Track 2 single-frame extension: blind inference + separate AI Hub annotation agreement.
Not a pre-contact split: there is no verified event time in this source.
One frame per file. Earliest frame with one marked pedestrian and multiple candidates
if available, else earliest frame with one marked pedestrian. No selection by model output.
"""
import argparse,csv,fcntl,os,subprocess,sys,time
from pathlib import Path
from statistics import mean
from dsik_t2_audit import parse
import dsik_track2 as d
from ai_model.track2 import run_track2_v2 as runner

BASE=d.BASE
IN=BASE/'intake'
OUT=BASE/'source_single_v1'
os.umask(0o077)

def flag(v):
    if v is True or (type(v)==int and v==1) or (type(v)==str and v.lower() in ('true','1')):return True
    if v is None or v is False or (type(v)==int and v==0) or (type(v)==str and v.lower() in ('false','0','')):return False
    raise ValueError('unknown isObjectA value')

def marked(a,cache):
    ann={};seen=set()
    for f in sorted((cache/a['clip']).glob('*.json')):
        j=d.read(f)
        if 'sequence_frame_number' not in j:continue
        k=str(int(j['sequence_frame_number']))
        if k not in a['boxes']:continue
        people=[]
        for o in j['objects']:
            if o['category']!='pedestrian':continue
            x,y,w,h=o['bbox']
            people.append(([x,y,x+w,y+h],flag(o.get('isObjectA')),flag(o.get('isObjectB'))))
        people.sort(key=lambda x:x[0])
        boxes=[p[0] for p in people]
        d.require(k not in seen and boxes==a['boxes'][k],'annotation/inventory mismatch '+a['clip'])
        seen.add(k)
        target=[i for i,(_,yes,_) in enumerate(people,1) if yes]
        if len(target)==1 and not any(p[2] for p in people) and len({tuple(x) for x in boxes})==len(boxes):
            ann[k]=target[0]
    d.require(seen==set(a['boxes']),'missing labels '+a['clip'])
    return ann

def freeze(p,v):
    if p.exists():d.require(d.read(p)==v,'input changed, preserving existing '+p.name)
    else:d.save(p,v)

def prepare():
    inventory=d.read(IN/'inventory.json')['items']
    inputs=[];refs={};omitted=[];drafts={};seen=set()
    for a in inventory:
        d.require(a['sha'] not in seen,'duplicate video');seen.add(a['sha'])
        tags=marked(a,IN/'cache');drafts[a['clip']]=tags
        if not tags:
            omitted.append(a['clip']);continue
        k=min(tags,key=lambda k:(len(a['boxes'][k])<2,int(k)))
        boxes=a['boxes'][k];target=tags[k]
        idx=int(k)-1
        path=Path(a['path']).resolve()
        d.require(path.is_relative_to(IN.resolve()) and path.is_file(),'source path')
        i='extra_'+a['clip']+'_f'+k
        inputs.append(dict(item_id=i,clip_id=a['clip'],decision_frame_index=idx,
            decision_time_s=a['times'][idx],video_relpath=str(path.relative_to(IN.resolve())),sha=a['sha'],
            width=a['size'][0],height=a['size'][1],candidate_ids=list(range(1,len(boxes)+1)),
            candidates=[dict(candidate_id=j,bbox_xyxy_px=b) for j,b in enumerate(boxes,1)]))
        refs[i]=dict(target=target,box=boxes[target-1],flagged=bool(a['similar']))
    print('SOURCE 후보',len(inventory),'단일 사고 보행자 표시가 있는 파일',len(inputs),
          '여러 명 중 선택',sum(len(t['candidate_ids'])>1 for t in inputs),'표시 불충분',len(omitted),flush=True)
    print('파일별 한 장. 여러 명이면 여러 명 중 대상이 한 명 표시된 첫 장 우선. 최초 접촉 시점 미검수.',flush=True)
    d.require(inputs,'no uniquely marked pedestrian. Inspect source schema before running.')
    protocol=dict(inventory=d.sha(IN/'inventory.json'),script=d.sha(Path(__file__)),audit=d.sha(Path(__file__).with_name('dsik_t2_audit.py')),
        model_code=d.sha(d.P),runner=d.sha(Path(runner.__file__)),prompts=[d.COMMON,d.BOX],
        model_configs={m:d.sha(ck/'config.json') for m,ck in d.CK.items()},
        task='frame annotation agreement only; time and incident identity unverified')
    freeze(OUT/'protocol.json',protocol)
    freeze(OUT/'inputs.json',inputs);freeze(OUT/'private_refs.json',refs)
    freeze(OUT/'private_marks.json',drafts);freeze(OUT/'omitted.json',omitted)
    return inputs

def question(t,task):
    if task=='box':return d.BOX
    return d.COMMON+'마지막 화면의 후보 '+str(t['candidate_ids'])+' 중 하나를 {"target_id":정수} 형식으로 답한다.'

def metadata(t,m,task):
    return dict(model=m,task=task,item=t['item_id'],sha256=t['sha'],indices=[t['decision_frame_index']],prompt=question(t,task))

def worker(m):
    data=d.read(OUT/'inputs.json');tic=time.monotonic();infer=None;new=0
    for j,t in enumerate(data,1):
        path=OUT/'raw'/m/t['item_id'];pair=None
        for task in ('select','box'):
            f=path/(task+'.json');meta=metadata(t,m,task)
            if f.exists():
                v=d.read(f);d.require(v['meta']==meta and isinstance(v['raw'],str),'cache mismatch');continue
            if pair is None:
                seq,marked_img,_,audit=runner.prepare_item(t,IN,'single')
                d.require(audit['video_sha256']==t['sha'] and len(seq)==1 and seq[0][0]==t['decision_frame_index'],'frame alignment')
                pair={'select':marked_img,'box':seq[0][2]}
            if infer is None:
                d.gpu_free();print('LOADING',m,flush=True);infer=d.engine(m)
            raw=infer([pair[task]],meta['prompt'])
            d.save(f,dict(meta=meta,raw=raw));new+=1
        if j==1 or j%10==0 or j==len(data):
            print('RUN',m,str(j)+'/'+str(len(data)),'새 응답',new,'경과',round(time.monotonic()-tic),'초',flush=True)

def score():
    data=d.read(OUT/'inputs.json');refs=d.read(OUT/'private_refs.json');results=[]
    for t in data:
        i=t['item_id'];ref=refs[i];target=ref['target']
        cs=t['candidates']
        bottom=max(c['bbox_xyxy_px'][3] for c in cs)
        ties=sum(c['bbox_xyxy_px'][3]==bottom for c in cs)
        rate=int(ref['box'][3]==bottom)/ties
        for m in d.MODELS:
            decoded={}
            for task in ('select','box'):
                v=d.read(OUT/'raw'/m/i/(task+'.json'))
                d.require(v['meta']==metadata(t,m,task),'response mismatch')
                decoded[task]=parse(v['raw'],task,t)[0]
            u=d.iou(decoded['box'],ref['box'])
            results.append(dict(item=i,model=m,flagged=ref['flagged'],people=len(cs),
                select_valid=int(decoded['select'] is not None),box_valid=int(decoded['box'] is not None),
                select=int(decoded['select']==target),loc50=int(u>=.5),joint=int(decoded['select']==target and u>=.5),
                iou=u,bottom=rate,uniform=1/len(cs)))
    with (OUT/'detail.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(results[0]));w.writeheader();w.writerows(results)
    stats=[]
    print('SOURCE_RESULTS 원천 라벨과의 일치. 접촉 전 2초 성능 및 독립 사고 수로 해석 금지.')
    print('모델 그룹 파일수 | 유효 선택/좌표 | 대상 일치 | 위치 IoU>=0.5 | 둘 다 | 평균 IoU | 맨 아래 선택 기대값')
    for m in d.MODELS:
        rr=[x for x in results if x['model']==m]
        for label,pred in [('all',lambda x:True),('multiple',lambda x:x['people']>1),
                ('unflagged',lambda x:not x['flagged']),('unflagged_multiple',lambda x:not x['flagged'] and x['people']>1),
                ('multiple_bottom_miss',lambda x:x['people']>1 and x['bottom']==0)]:
            ss=[x for x in rr if pred(x)]
            if not ss:continue
            z={k:sum(x[k] for x in ss) for k in ['select_valid','box_valid','select','loc50','joint']}
            z.update({k:mean(x[k] for x in ss) for k in ['iou','bottom','uniform']})
            stats.append(dict(model=m,subset=label,n=len(ss),**z))
            print(m,label,len(ss),f"{z['select_valid']}/{z['box_valid']}",z['select'],z['loc50'],z['joint'],f"{z['iou']:.3f}",f"{z['bottom']:.1%}")
    d.save(OUT/'summary.json',dict(unit='one representative frame per file; unverified event time',files=len(data),rows=stats))
    print('SOURCE_DONE',len(data),'영상 파일',len(results)*2,'응답',flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['start','worker','batch','prepare','score','status'])
    p.add_argument('model',nargs='?',choices=d.MODELS)
    a=p.parse_args()
    OUT.mkdir(exist_ok=True,parents=True);log=OUT/'progress.log'
    if a.action=='status':
        print('\n'.join(log.read_text(errors='replace').splitlines()[-16:]) if log.exists() else 'no log');return
    if a.action=='worker':
        d.require(a.model in d.MODELS,'choose model');worker(a.model);return
    if a.action=='start' and (OUT/'summary.json').exists():
        score();return
    if a.action=='start':
        with (OUT/'start.lock').open('a') as lock:
            try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:print('이미 실행 중',log);return
            d.gpu_free();data=prepare()
            with log.open('a') as writer:
                proc=subprocess.Popen([sys.executable,'-u',str(Path(__file__).resolve()),'batch'],
                    stdin=subprocess.DEVNULL,stdout=writer,stderr=subprocess.STDOUT,start_new_session=True,pass_fds=(lock.fileno(),))
            print('SOURCE_STARTED',proc.pid,len(data)*4,'예정 응답','\ntail -16',log,flush=True)
            return
    if a.action=='prepare':prepare();return
    if a.action=='score':score();return
    with (BASE/'device.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        prepare()
        for m in d.MODELS:subprocess.run([sys.executable,'-u',str(Path(__file__).resolve()),'worker',m],check=True)
        score()
if __name__=='__main__':main()