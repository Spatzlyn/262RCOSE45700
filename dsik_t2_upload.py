"""Private, one-use transfer from a browser on a VS Code SSH client.
Forward only to localhost. This server never lists or serves uploaded files.
"""
from http.server import HTTPServer,BaseHTTPRequestHandler
from pathlib import Path
import hashlib,json,os,secrets,shutil,tempfile,time,zipfile,re,unicodedata,zlib

ROOT=Path.home()/'dsik-t2-1217'/'training'
NAMES=('TL_차대보행자_이미지_횡단보도없음.zip','TS_차대보행자_영상_횡단보도없음.zip')
LIMITS=(256*1024**2,4*1024**3)
PORT=8790
BUNDLE_LIMIT=5*1024**3
PAGE=r"""<!doctype html>
<html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>DSIK Track 2 파일 전송</title>
<style>
body{margin:0;background:#f1f5fb;color:#14253a;font:16px/1.65 system-ui,sans-serif}
main{max-width:620px;margin:8vh auto;background:white;padding:38px;border-radius:18px}
h1{margin:4px 0 12px;font-size:27px}b{color:#2153c4}h3{margin:0;font-size:17px}
article{margin:20px 0;padding:18px;background:#f6f9ff;border-radius:9px}
progress{width:100%;accent-color:#2165de}p{margin:0 0 8px;color:#51667e}
small{display:block;overflow-wrap:anywhere}input,button{font:inherit;max-width:100%}
button{background:#2153c4;color:#fff;border:0;border-radius:10px;padding:10px 28px;cursor:pointer}
button:disabled{opacity:.45}#msg{margin:14px 0;font-weight:600}#pick{margin:8px 0}
</style>
<main><b>DSIK &nbsp; / &nbsp; TRACK 2</b>
<h1>사고 영상과 보행자 라벨 전송</h1>
<p>AI Hub에서 받은 묶음 ZIP 하나를 그대로 선택하세요. 서버에서 영상과 라벨을 자동으로 찾아요. 개별 ZIP 두 개도 지원해요.</p>
<div id="rows"></div>
<input id="pick" type="file" multiple accept=".zip" aria-label="ZIP 파일 선택">
<div id="msg" role="status">묶음 ZIP 하나 또는 개별 ZIP 두 개를 선택하세요.</div>
<button id="go" disabled>서버로 전송</button>
</main><script>
let bundle=null;
const names=@@FILES@@,done=@@DONE@@,files={},get=id=>document.getElementById(id);
const pick=get('pick'),msg=get('msg'),go=get('go');
function show(i,label,pct){get('s'+i).textContent=label;get('p'+i).value=pct}
names.forEach((name,i)=>{
let el=document.createElement('article');
el.innerHTML='<h3>'+(i?'사고 영상':'프레임별 보행자 라벨')+'</h3><small>'+name+'</small><progress id="p'+i+'" max="100"></progress><div id="s'+i+'"></div>';
get('rows').append(el);show(i,done[i]?'파일 검증 완료':'선택 대기',done[i]?100:0)
});
const slot=f=>names.findIndex(n=>n.toLowerCase()===f.name.normalize('NFC').toLowerCase().replace(/ ?\(\d+\)(?=\.zip$)/,''));
function resetFiles(){
bundle=null;
for(let i=0;i<2;i++){delete files[i];if(!done[i])show(i,'선택 대기',0)}
}
pick.onchange=()=>{
let chosen=Array.from(pick.files);if(!chosen.length)return;
go.disabled=true;
if(chosen.some(f=>!f.size||!f.name.toLowerCase().endsWith('.zip'))){
resetFiles();msg.textContent='비어 있지 않은 ZIP 파일을 선택하세요.';return}
if(chosen.some(f=>slot(f)<0)){
resetFiles();
if(chosen.length!==1){msg.textContent='묶음 ZIP은 한 번에 하나만 선택하세요.';return}
bundle=chosen[0];
if(bundle.size>@@MAX@@){msg.textContent='묶음 ZIP이 5GB를 넘어요. 훈련용 영상과 라벨만 담긴 파일을 선택하세요.';return}
for(let i=0;i<2;i++)if(!done[i])show(i,'묶음 ZIP에서 자동 확인',0);
msg.textContent='묶음 ZIP 선택 완료  '+bundle.name+' ('+(bundle.size/1048576).toFixed(1)+' MB)';
go.disabled=false;return
}
if(bundle)resetFiles();
for(let f of chosen){
let i=slot(f);
if(done[i])continue;
files[i]=f;show(i,'선택 완료  '+(f.size/1048576).toFixed(1)+' MB',0)
}
go.disabled=!names.every((_,i)=>done[i]||files[i]);
msg.textContent=go.disabled?'나머지 파일을 추가해 주세요.':'두 파일 확인 완료';
};
function upload(i,file){
return new Promise((resolve,reject)=>{
const req=new XMLHttpRequest();
req.open('PUT',i===null?'bundle':'z'+i);req.setRequestHeader('Content-Type','application/octet-stream');
req.upload.onprogress=e=>{if(e.lengthComputable){let pct=Math.floor(e.loaded/e.total*100);for(let j of (i===null?[0,1]:[i]))if(!done[j])show(j,pct===100?'서버에서 ZIP 검사 중':'전송 중  '+pct+'%',pct)}};
req.onload=()=>req.status===200?resolve():reject(Error(req.responseText));
req.onerror=()=>reject(Error('SSH 포트 연결을 확인해 주세요.'));
req.send(file);
})}
go.onclick=async()=>{
pick.disabled=go.disabled=true;msg.textContent='전송이 끝날 때까지 이 창을 열어 두세요.';
try{
if(bundle)await upload(null,bundle);
for(let i=0;i<names.length;i++){
if(done[i])continue;if(!bundle)await upload(i,files[i]);done[i]=true;
show(i,'서버 저장 및 ZIP 검사 완료',100)}
msg.textContent='전송 완료. 두 ZIP 파일을 서버에 저장했고 압축 오류가 없어요.';
go.hidden=pick.hidden=true
}catch(e){msg.textContent=e.message;for(let i=0;i<2;i++)if(!done[i])show(i,'저장되지 않음',0);go.disabled=pick.disabled=false}
};
</script></html>"""

def verify(file,i):
    if file.is_symlink() or not file.is_file() or not 0<file.stat().st_size<=LIMITS[i]:
        raise ValueError('대상 파일의 크기나 형식을 확인해 주세요.')
    with zipfile.ZipFile(file) as z:
        entries=z.infolist()
        if sum(x.file_size for x in entries)>12*1024**3:
            raise ValueError('압축을 풀었을 때의 크기가 허용 범위를 넘습니다.')
        suffix=('.json','.mp4')[i]
        n=sum(x.filename.lower().endswith(suffix) for x in entries)
        if not n or z.testzip() is not None:
            raise ValueError('ZIP 내용이나 CRC 오류. 원본 파일을 확인해 주세요.')
        return n


class BundleError(ValueError):
    """Only messages safe to display in the browser."""

def member_path(m):
    name=m.filename
    if not m.flag_bits & 0x800 and not name.isascii():
        try:
            raw=name.encode('cp437')
            for codec in ('utf8','cp949'):
                try:name=raw.decode(codec);break
                except UnicodeError:pass
        except UnicodeError:pass
    return Path(unicodedata.normalize('NFC',name).replace('\\','/'))

def stage_bundle(src,work,done):
    """Copy only recognized members to fixed paths. Never extract arbitrary paths."""
    archives=[{},{}]; raw=[{},{}]
    clip=re.compile(r'bb_1_\d+_pedestrian_[\w-]+',re.I)
    with zipfile.ZipFile(src) as outer:
        if len(outer.filelist)>150000:raise BundleError('묶음 안의 파일 수가 너무 많아요.')
        for m in outer.infolist():
            if m.is_dir():continue
            path=member_path(m)
            if ('..' in path.parts or path.is_absolute() or '__MACOSX' in path.parts
                or path.name.startswith('._') or re.match(r'^[A-Za-z]:',str(path))):continue
            leaf=re.sub(r' ?\(\d+\)(?=\.zip(?:$|\.))','',path.name,flags=re.I)
            for i,name in enumerate(NAMES):
                if done[i]:continue
                match=re.fullmatch(re.escape(name)+r'(?:\.(?:part)?(\d{1,6}))?',leaf,flags=re.I)
                if match:
                    key=int(match[1]) if match[1] is not None else -1
                    if key in archives[i]:raise BundleError('같은 종류의 ZIP이 여러 개 있어요. 한 쌍이 담긴 묶음을 선택하세요.')
                    archives[i][key]=m
                    break
            else:
                # Some downloads contain expanded files. Keep only first-person
                # candidates with names accepted by dsik_t2_intake.py.
                if any(v.lower().endswith('.validation') or v.upper().startswith(('VS_','VL_')) for v in path.parts):continue
                if path.suffix.lower()=='.mp4' and clip.fullmatch(path.stem):
                    i,entry=1,path.stem+'.mp4'
                elif path.suffix.lower()=='.json' and clip.fullmatch(path.parent.name) and re.fullmatch(r'[\w.-]+',path.name):
                    i,entry=0,path.parent.name+'/'+path.stem+'.json'
                else:continue
                if entry in raw[i]:raise BundleError('서로 다른 폴더에 같은 이름의 영상 또는 라벨이 있어요.')
                raw[i][entry]=m
        needed=sum(m.file_size for i in range(2) if not done[i] for m in (archives[i] or raw[i]).values())
        if shutil.disk_usage(work).free<needed+1024**3:raise BundleError('서버에 ZIP을 풀 공간이 부족합니다.')
        prepared={}
        for i in range(2):
            if done[i]:continue
            out=work/('part'+str(i)+'.zip')
            parts=archives[i]
            if parts:
                keys=sorted(parts)
                if keys!=[-1] and (keys[0] not in (0,1) or keys[-1]-keys[0]+1!=len(keys)):
                    raise BundleError('분할 ZIP의 순서가 맞지 않거나 일부가 빠졌어요.')
                if sum(m.file_size for m in parts.values())>LIMITS[i]:
                    raise BundleError('내부 ZIP 용량이 너무 커요.')
                with out.open('xb') as f:
                    for k in keys:
                        with outer.open(parts[k]) as stream:shutil.copyfileobj(stream,f,1024**2)
            elif raw[i]:
                if sum(m.file_size for m in raw[i].values())>LIMITS[i]:
                    raise BundleError('영상 또는 라벨 용량이 너무 커요.')
                with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_STORED,allowZip64=True) as dest:
                    for entry,m in raw[i].items():
                        with outer.open(m) as stream,dest.open(entry,'w',force_zip64=True) as f:
                            shutil.copyfileobj(stream,f,1024**2)
            else:raise BundleError('묶음 안에서 '+NAMES[i]+' 파일을 찾지 못했어요.')
            prepared[i]=(out,verify(out,i))
        return prepared

def publish(prepared,paths,done):
    # Check the entire pair before publishing anything and never replace an existing ZIP.
    made=[]
    try:
        for i,(out,count) in prepared.items():
            os.link(out,paths[i]);made.append(i)
    except OSError:
        for i in made:
            if paths[i].samefile(prepared[i][0]):paths[i].unlink()
        raise
    for i,(out,count) in prepared.items():
        done[i]=True
        print('OK',NAMES[i],out.stat().st_size,'bytes',count,'entries',flush=True)

def serve(dest=ROOT,port=PORT):
    os.umask(0o077)
    dest.mkdir(parents=True,exist_ok=True)
    if dest.is_symlink():raise ValueError('Unexpected symlink')
    paths=[dest/name for name in NAMES]
    done=[False,False]
    for i,f in enumerate(paths):
        if f.exists():
            verify(f,i);done[i]=True
    if all(done):
        print('두 파일 모두 이미 저장되어 있고 검사에 통과했습니다.');return
    prefix='/'+secrets.token_urlsafe(32)+'/'
    deadline=time.monotonic()+3600
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def setup(self):
            super().setup();self.connection.settimeout(120)
        def send(self,status,body,kind='text/plain'):
            payload=body.encode('utf-8')
            self.send_response(status)
            for key,val in [('Content-Type',kind+'; charset=utf-8'),('Content-Length',str(len(payload))),
               ('Cache-Control','no-store'),('X-Frame-Options','DENY'),('Referrer-Policy','no-referrer'),
               ('X-Content-Type-Options','nosniff'),('Content-Security-Policy',
                 "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")]:
                self.send_header(key,val)
            self.end_headers();self.wfile.write(payload)
        def do_GET(self):
            if self.path!=prefix:return self.send(404,'Not found')
            self.send(200,PAGE.replace('@@MAX@@',str(BUNDLE_LIMIT)).replace('@@FILES@@',json.dumps(NAMES,ensure_ascii=False)).replace('@@DONE@@',json.dumps(done)),'text/html')
        def do_PUT(self):
            bundle=self.path==prefix+'bundle'
            if not bundle and self.path not in [prefix+'z0',prefix+'z1']:return self.send(404,'Not found')
            if self.headers.get('Content-Type')!='application/octet-stream' or self.headers.get('Sec-Fetch-Site','same-origin')!='same-origin':
                return self.send(403,'Forbidden')
            i=None if bundle else int(self.path[-1])
            if not bundle and (done[i] or paths[i].exists()):return self.send(409,'기존 파일을 보존합니다.')
            try:length=int(self.headers.get('Content-Length','0'))
            except ValueError:length=0
            if not 0<length<=(BUNDLE_LIMIT if bundle else LIMITS[i]):return self.send(413,'파일 크기를 확인해 주세요.')
            if shutil.disk_usage(dest).free<length+1024**3:return self.send(507,'서버 저장 공간이 부족합니다.')
            try:
                with tempfile.TemporaryDirectory(dir=dest) as scratch:
                    tmp=Path(scratch)/'upload.partial'
                    digest=hashlib.sha256()
                    with tmp.open('xb') as f:
                        left=length
                        while left:
                            data=self.rfile.read(min(left,1024**2))
                            if not data:raise ValueError('전송이 중단됐어요. 다시 시도해 주세요.')
                            f.write(data);digest.update(data);left-=len(data)
                        f.flush();os.fsync(f.fileno())
                    prepared=stage_bundle(tmp,Path(scratch),done) if bundle else {i:(tmp,verify(tmp,i))}
                    publish(prepared,paths,done)
                    print('Received SHA256',digest.hexdigest(),flush=True)
            except BundleError as e:
                return self.send(422,str(e))
            except (ValueError,RuntimeError,OSError,zipfile.BadZipFile,EOFError,zlib.error) as e:
                print('FAILED',type(e).__name__,flush=True)
                return self.send(422,'ZIP 전송 또는 파일 검사에 실패했어요. 원본을 확인해 주세요.')
            self.send(200,'OK')
    with HTTPServer(('127.0.0.1',port),Handler) as server:
        server.timeout=2
        print('VS Code에서 아래 링크를 Ctrl+클릭하세요. 비공개 포트만 사용하고 링크는 공유하지 마세요.')
        print('http://127.0.0.1:'+str(server.server_port)+prefix,flush=True)
        while not all(done) and time.monotonic()<deadline:server.handle_request()
    print('UPLOAD_COMPLETE' if all(done) else 'TIMEOUT',flush=True)
if __name__=='__main__':serve()
