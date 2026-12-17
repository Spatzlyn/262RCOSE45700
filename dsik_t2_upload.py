"""Private, one-use transfer from a browser on a VS Code SSH client.
Forward only to localhost. This server never lists or serves uploaded files.
"""
from http.server import HTTPServer,BaseHTTPRequestHandler
from pathlib import Path
import hashlib,json,os,secrets,shutil,tempfile,time,zipfile

ROOT=Path.home()/'dsik-t2-1217'/'training'
NAMES=('TL_차대보행자_이미지_횡단보도없음.zip','TS_차대보행자_영상_횡단보도없음.zip')
LIMITS=(256*1024**2,4*1024**3)
PORT=8789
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
<p>선택한 ZIP을 VS Code의 SSH 연결을 통해 서버로 전송해요. 이미 저장된 파일은 덮어쓰지 않아요.</p>
<div id="rows"></div>
<input id="pick" type="file" multiple accept=".zip" aria-label="ZIP 파일 선택">
<div id="msg" role="status">파일을 함께 선택하거나 하나씩 추가해 주세요.</div>
<button id="go" disabled>서버로 전송</button>
</main><script>
const names=@@FILES@@,done=@@DONE@@,files={},get=id=>document.getElementById(id);
const pick=get('pick'),msg=get('msg'),go=get('go');
function show(i,label,pct){get('s'+i).textContent=label;get('p'+i).value=pct}
names.forEach((name,i)=>{
let el=document.createElement('article');
el.innerHTML='<h3>'+(i?'사고 영상':'프레임별 보행자 라벨')+'</h3><small>'+name+'</small><progress id="p'+i+'" max="100"></progress><div id="s'+i+'"></div>';
get('rows').append(el);show(i,done[i]?'파일 검증 완료':'선택 대기',done[i]?100:0)
});
pick.onchange=()=>{
let err=[];
for(let f of pick.files){
let i=names.indexOf(f.name.normalize('NFC').replace(/ \(\d+\)(?=\.zip$)/,''));
if(i<0||!f.size){err.push(f.name+' 파일을 확인해 주세요.');continue}
if(done[i])continue;
files[i]=f;show(i,'선택 완료  '+(f.size/1048576).toFixed(1)+' MB',0)
}
go.disabled=!names.every((_,i)=>done[i]||files[i]);
msg.textContent=err.join(' ')||(go.disabled?'나머지 파일을 추가해 주세요.':'두 파일 확인 완료');
};
function upload(i,file){
return new Promise((resolve,reject)=>{
const req=new XMLHttpRequest();
req.open('PUT','z'+i);req.setRequestHeader('Content-Type','application/octet-stream');
req.upload.onprogress=e=>{if(e.lengthComputable){let pct=Math.floor(e.loaded/e.total*100);show(i,pct===100?'압축 파일 검사 중':'전송 중  '+pct+'%',pct)}};
req.onload=()=>req.status===200?resolve():reject(Error(req.responseText));
req.onerror=()=>reject(Error('SSH 포트 연결을 확인해 주세요.'));
req.send(file);
})}
go.onclick=async()=>{
pick.disabled=go.disabled=true;msg.textContent='전송이 끝날 때까지 이 창을 열어 두세요.';
try{
for(let i=0;i<names.length;i++){
if(done[i])continue;await upload(i,files[i]);done[i]=true;
show(i,'서버 저장 및 ZIP 검사 완료',100)}
msg.textContent='전송 완료. 두 ZIP 파일을 서버에 저장했고 압축 오류가 없어요.';
go.hidden=pick.hidden=true
}catch(e){msg.textContent=e.message;go.disabled=pick.disabled=false}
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
            self.send(200,PAGE.replace('@@FILES@@',json.dumps(NAMES,ensure_ascii=False)).replace('@@DONE@@',json.dumps(done)),'text/html')
        def do_PUT(self):
            if self.path not in [prefix+'z0',prefix+'z1']:return self.send(404,'Not found')
            if self.headers.get('Content-Type')!='application/octet-stream' or self.headers.get('Sec-Fetch-Site','same-origin')!='same-origin':
                return self.send(403,'Forbidden')
            i=int(self.path[-1])
            if done[i] or paths[i].exists():return self.send(409,'기존 파일을 보존합니다.')
            try:length=int(self.headers.get('Content-Length','0'))
            except ValueError:length=0
            if not 0<length<=LIMITS[i]:return self.send(413,'파일 크기를 확인해 주세요.')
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
                    count=verify(tmp,i)
                    os.link(tmp,paths[i])
                    done[i]=True
                    print('OK',NAMES[i],length,'bytes',count,'entries',digest.hexdigest(),flush=True)
            except (ValueError,RuntimeError,OSError,zipfile.BadZipFile,EOFError) as e:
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
