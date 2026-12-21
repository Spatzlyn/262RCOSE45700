"""Fixed compact protocol on previously unseen, sealed states. No reference fed to generate."""
import argparse,zipfile
from collections import Counter,defaultdict
from statistics import mean
from .build import Path,sha,read,write,dump,csvout
from .review import KEYS
from ai_model.track1.followup import generate,views,load_model,interpret,PROMPT,save,check_inputs
from PIL import Image

def verify(folder):
    for f,h in read(folder/'lock.json').items():
        if sha(folder/f)!=h:raise ValueError('Frozen data changed '+f)

def run(folder,root,key,ck):
    verify(folder)
    manifest=dict(read(folder/'inputs.json'),scope='diagnostic',schema_version='1.1-review',split_version='expansion',freeze_hash=None)
    paths=check_inputs(manifest,root.parent/'images')
    m=read(root/f'model/kakao_diag_{key}/run.json')
    if sha(ck/'config.json')!=m['model']['config_sha256']:raise ValueError('Checkpoint config mismatch')
    out=folder/'runs'/key
    meta=dict(prompt=PROMPT,model=m['model'],settings=m['decoding'],lock=sha(folder/'lock.json'),
              protocol=sha(Path(__file__).resolve().parents[1]/'ai_model/track1/followup.py'))
    if (out/'meta.json').exists() and read(out/'meta.json')!=meta:raise ValueError('Changed settings')
    save(out/'meta.json',meta);loaded=None
    for arm in ('compact','zoom'):
        for i,path in paths.items():
            target=out/arm/(i+'.json')
            if target.exists():continue
            if loaded is None:loaded=load_model(ck,m['model']['quantization'])
            proc,model,config=loaded
            with Image.open(path) as im:imgs,rects=views(im.convert('RGB'),arm=='zoom')
            print(key,arm,i,flush=True)
            ans=generate(proc,model,config['model_type']=='gemma4',imgs,m['decoding'])
            save(target,dict(ans,item_id=i,input_sha256=sha(path),rectangles=rects))

def score(folder):
    verify(folder);gt=read(folder/'states.json');states=gt['states'];n=len(states)
    hashes={r['item_id']:r['image_sha256'] for r in read(folder/'inputs.json')['items']}
    summary=dict(images=n,recordings=len(set(gt['groups'].values())),method=gt['method'],
        always_P=sum(s[k]=='P' for s in states.values() for k in KEYS),denominator=3*n,
        distributions={k:Counter(s[k] for s in states.values()) for k in KEYS},runs={})
    details=[];settings=[]
    for key in 'ab':
        out=folder/'runs'/key;m=read(out/'meta.json')
        if m['lock']!=sha(folder/'lock.json'):raise ValueError('Changed lock')
        settings.append((m['prompt'],m['settings'],m['protocol']))
        for arm in ('compact','zoom'):
            c=Counter();grouped=defaultdict(list);conf={k:Counter() for k in KEYS}
            for i,s in states.items():
                p=read(out/arm/(i+'.json'))
                if p['item_id']!=i or p['input_sha256']!=hashes[i]:raise ValueError(i)
                ok,ans,_,errors=interpret(i,p,False);c['format_pass']+=int(ok)
                for k in KEYS:
                    v=ans.get(k,'missing');hit=v==s[k];conf[k][s[k]+'>'+v]+=1
                    c[k]+=int(hit);c['state_correct']+=int(hit);c['strict_correct']+=int(ok and hit)
                    grouped[gt['groups'][i]].append(int(hit))
                    details.append(dict(model=key,arm=arm,item=i,relation=k,expected=s[k],predicted=v,valid=ok,errors=str(errors)))
            summary['runs'][key+'_'+arm]=dict(c,confusion=conf,recording_macro=mean(mean(v) for v in grouped.values()))
    if settings[0]!=settings[1]:raise ValueError('Model settings differ')
    write(folder/'scores.json',summary);csvout(folder/'details.csv',details)
    with zipfile.ZipFile(folder/'Evaluation.zip','w',zipfile.ZIP_DEFLATED) as z:
        for p in [folder/'scores.json',folder/'details.csv',folder/'lock.json',*sorted((folder/'runs').rglob('*.json'))]:z.write(p,p.relative_to(folder))
    print(dump(summary))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('folder',type=Path);p.add_argument('root',type=Path)
    p.add_argument('a',type=Path);p.add_argument('b',type=Path);args=p.parse_args()
    import subprocess,sys
    if __import__('os').environ.get('EXPAND_MODEL') in ('a','b'):
        k=__import__('os').environ['EXPAND_MODEL'];run(args.folder,args.root,k,getattr(args,k))
    else:
        import os
        for k in 'ab':subprocess.run([sys.executable,'-m','benchmark_expand.evaluate',*sys.argv[1:]],env=dict(os.environ,EXPAND_MODEL=k),check=True)
        score(args.folder)
