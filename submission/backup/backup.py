"""Team1 application backup. Run locally on the team's Ubuntu instance."""
from pathlib import Path
import hashlib,json,os,shutil,subprocess,sys,zipfile,traceback
os.umask(0o077)
base=Path(os.getenv('TEAM1_DATA','/data'))
store=Path(os.getenv('TEAM1_STORE',str(base/'backend-store')))
road=base/'aihub_71784'
final=road/'final_1210'
out=Path(sys.argv[1]).resolve()
repo=Path(__file__).resolve().parents[2]
errors=[];skips=[];done=[]
def note(x):
 errors.append(str(x));print('CHECK',x,flush=True)
def sha(f):
 h=hashlib.sha256()
 with f.open('rb') as r:
  for b in iter(lambda:r.read(1048576),b''):h.update(b)
 return h.hexdigest()
def write(name,data):
 f=out/name;tmp=f.with_suffix(f.suffix+'.tmp');tmp.write_text(data);tmp.replace(f)
def status(state):
 write('STATUS.txt','\n'.join([state,*done,*errors])+'\n')
def read(f):return json.loads(f.read_text(encoding='utf-8-sig'))
def records(f):return [json.loads(s) for s in f.read_text(encoding='utf-8-sig').splitlines() if s.strip()]
def safe(p):
 n=p.name.lower()
 return not (p.is_symlink() or n.startswith(('.', 'media_', 'extra_packages_', 'backup_')) or n in ('__pycache__','venv','node_modules','cache','credentials','id_rsa','id_ed25519','authorized_keys','known_hosts','wandb') or n.endswith(('.pem','.key','.p12','.pfx','.pyc','.safetensors','.pth','.ckpt','.gguf','.pt','.bin','.env')) or any(x in n for x in ('password','secret','credential','access_token','private_key')))
def walk(p):
 if not safe(p):skips.append(str(p));return
 if p.is_file():yield p
 elif p.is_dir():
  try:
   for q in sorted(p.iterdir()):yield from walk(q)
  except OSError as e:note(e)
 else:note('missing '+str(p))
def addtree(files,p,dest):
 for f in walk(p):files[str(Path(dest)/f.relative_to(p))]=f
def pack(name,files):
 print('PACK',name,len(files),flush=True);status('PACK '+name)
 total=sum(f.stat().st_size for f in files.values())
 if shutil.disk_usage(out).free<total+512*1024**2:raise RuntimeError('Insufficient space for '+name)
 tmp=out/(name+'.part');before={};included=[]
 with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=2,allowZip64=True) as z:
  for k,f in sorted(files.items()):
   try:
    st=f.stat();before[f]=(st.st_size,st.st_mtime_ns)
    z.write(f,k,compress_type=zipfile.ZIP_STORED if f.suffix.lower() in ('.mp4','.png','.jpg','.zip','.gz') else zipfile.ZIP_DEFLATED)
    included.append(k)
   except OSError as e:note(e)
  z.writestr('INVENTORY.txt','\n'.join(included))
 for f,v in before.items():
  if not f.exists() or (f.stat().st_size,f.stat().st_mtime_ns)!=v:note('changed during copy '+str(f))
 with zipfile.ZipFile(tmp) as z:
  if z.testzip():raise RuntimeError('CRC failure '+name)
 target=out/name;tmp.replace(target)
 write(name+'.sha256',sha(target)+'  '+name+'\n')
 done.append('READY '+name+' '+str(target.stat().st_size));print(done[-1],flush=True);status('RUNNING')
def core():
 files={}
 addtree(files,store,'backend-store')
 for name in ('items.jsonl','references_v11.jsonl','runs','track2','experiments/final_1210_validation/metrics.json'):
  if not (store/name).exists():note('missing store entry '+name)
 if not all((store/'runs'/name).exists() for name in ('kakao_diag_a','kakao_diag_b')):note('verify diagnostic runs in store')
 for n in ['dev_results.zip','newphotos_results.zip','scorephotos_results.zip','newvideos_results.zip','approved120.json','approved_video.json','new120.json','modelcheck.log']:
  f=final/'validation_v2'/n
  if f.is_file():files['aihub_71784/final_1210/validation_v2/'+n]=f
  else:note('missing '+n)
 for f in final.glob('*.json*'):
  if safe(f):files['aihub_71784/final_1210/'+f.name]=f
 for p in final.glob('polygon12-reviewed.*'):addtree(files,p,'aihub_71784/final_1210/'+p.name)
 addtree(files,final/'validation_v2/ablation_1210_v1','aihub_71784/final_1210/validation_v2/ablation_1210_v1')
 files['RESTORE.md']=repo/'submission/backup/README.md'
 for name,exe in [('inference',Path.home()/'infer/.venv/bin/python'),('backend',Path.home()/'backend/.venv/bin/python')]:
  if exe.exists():
   try:
    result=subprocess.check_output([str(exe),'-c','import importlib.metadata as m,sys;print(sys.version);print(chr(10).join(sorted(d.metadata["Name"]+"=="+d.version for d in m.distributions() if d.metadata["Name"])))'],text=True,timeout=30)
    write(name+'.txt',result);files['versions/'+name+'.txt']=out/(name+'.txt')
   except Exception as e:note(e)
 pack('01_core.zip',files)
def sources():
 files={};items=[]
 for path,loader in [(store/'items.jsonl',records),(final/'diagnostic_input.json',lambda p:read(p)['items']),(final/'validation_v2/new120.json',read)]+[(final/'benchmark_expansion/human100_c17b163d90ae523d'/part/'sealed/inputs.json',lambda p:read(p)['items']) for part in ['base50','contrast50']]:
  try:items.extend(loader(path))
  except Exception as e:note(str(path)+' '+str(e))
 for x in items:
  rel=x.get('image_relpath')
  if not rel:continue
  f=(road/'images'/rel).resolve()
  if not f.is_relative_to((road/'images').resolve()) or not f.is_file():
   if x.get('data_kind','real')=='real':note('image unavailable '+rel)
   continue
  if x.get('image_sha256') and sha(f)!=x['image_sha256']:note('hash mismatch '+rel)
  files['aihub_71784/images/'+rel]=f
  lab=road/'labels'/(rel+'.json')
  if lab.is_file():files['aihub_71784/labels/'+rel+'.json']=lab
  else:note('label unavailable '+rel)
 n=sum(k.startswith('aihub_71784/images/') for k in files)
 print('Selected images',n,flush=True)
 if n<219:note('expected at least 219 selected photos')
 addtree(files,base/'aihub_597/2.Validation','aihub_597/2.Validation')
 if sum(k.lower().endswith('.mp4') for k in files)<13:note('fewer than 13 video sources')
 pack('02_sources.zip',files)
def experiments():
 files={}
 addtree(files,final,'aihub_71784/final_1210')
 pack('03_experiments.zip',files)
if __name__=='__main__':
 print('Output',out,flush=True);status('START')
 for fn in (core,sources,experiments):
  try:fn()
  except Exception as e:traceback.print_exc();note(fn.__name__+' '+str(e))
 write('EXCLUSIONS.txt','\n'.join(skips))
 status('CHECK' if errors else 'COMPLETE')
 print((out/'STATUS.txt').read_text())
