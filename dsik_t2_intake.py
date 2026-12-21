"""Private DSIK Track 2 extension. index -> review (localhost only) -> seal -> --extra.
Human confirmation required. Source collision markers never determine contact times.
Reads extracted AI Hub 597 clips and frame labels or the two standard training ZIPs.
"""
import argparse,base64,csv,hashlib,io,json,math,os,re,secrets,shutil,sys,zipfile
from collections import Counter,defaultdict
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
from functools import lru_cache
import av
from PIL import Image
from dsik_track2 import BASE,V,HERE,read,save,require,sha
os.umask(0o077)
ROOT=BASE/'intake'
OLD=HERE/'docs/final/2026-12-06/track2_visual_43.csv'
VIDEO=re.compile(r'bb_1_\d+_pedestrian_[\w-]+',re.I)

def recover(n):
    if not n.isascii():
        try:return n.encode('cp437').decode('cp949')
        except UnicodeError:pass
    return n

def unpack(src):
    # Extract allowed leaf names only, never archive paths. Do not edit supplied data.
    dest=ROOT/'cache'
    for z in sorted(src.rglob('*.zip')):
        name=recover(z.name)
        if not name.startswith(('TS_차대보행자_영상_횡단보도없음','TL_차대보행자_이미지_횡단보도없음')):continue
        with zipfile.ZipFile(z) as f:
            require(sum(x.file_size for x in f.infolist()) < 12*1024**3,'unexpected archive size')
            for m in f.infolist():
                leaf=Path(m.filename.replace('\\','/'))
                if not m.is_dir() and leaf.suffix.lower()=='.mp4' and VIDEO.fullmatch(leaf.stem):
                    out=dest/leaf.name
                elif leaf.suffix.lower()=='.json' and VIDEO.fullmatch(leaf.parent.name) and re.fullmatch(r'[\w.-]+',leaf.name):
                    out=dest/leaf.parent.name/leaf.name
                else:continue
                if out.exists():
                    require(out.stat().st_size==m.file_size and sha(out)==hashlib.sha256(f.read(m)).hexdigest(),'conflicting download')
                    continue
                out.parent.mkdir(parents=True,exist_ok=True)
                tmp=out.with_suffix('.partial')
                with f.open(m) as fp, tmp.open('wb') as g:shutil.copyfileobj(fp,g)
                tmp.replace(out)
    return dest

def probe(path):
    times=[];size=None;finger=[]
    with av.open(str(path)) as v:
        for idx,frame in enumerate(v.decode(video=0)):
            if size is None:size=[frame.width,frame.height]
            require([frame.width,frame.height]==size and frame.time is not None,'bad frame')
            ts=float(frame.time)
            require(math.isfinite(ts) and (not times or ts>times[-1]),'bad timestamps')
            times.append(ts)
            if idx%6==0:
                p=list(frame.to_image().convert('L').resize((9,8)).getdata())
                finger.append(sum(int(p[k]>p[k+1])<<i for i,k in enumerate([j for j in range(72) if j%9<8])))
    require(len(times)>1,'empty video')
    return [round(z-times[0],7) for z in times],size,finger

def similar(a,b):
    # A conservative screening flag, not proof of distinct incidents.
    if not a or not b:return False
    return sum(min((x^y).bit_count() for y in b)<=6 for x in a)>=max(3,.45*len(a))

def labels(path,lab,ts,size):
    boxes={};seen=set()
    for f in sorted(lab.glob('*.json')):
        j=read(f)
        if 'sequence_frame_number' not in j:continue
        k=int(j['sequence_frame_number'])
        require(0<k<=len(ts) and k not in seen,'label index')
        seen.add(k)
        if j.get('video_file_name'):
            require(Path(j['video_file_name'].replace('\\','/')).stem==path.stem,'video id')
        require([int(j.get('width',size[0])),int(j.get('height',size[1]))]==size,'label resolution')
        bs=[]
        for obj in j['objects']:
            if obj['category']!='pedestrian':continue
            x,y,w,h=obj['bbox']
            require(0<=x<x+w<=size[0] and 0<=y<y+h<=size[1],'invalid box')
            bs.append([x,y,x+w,y+h])
        if bs:boxes[str(k)]=sorted(bs)
    require(boxes,'no usable boxes')
    return boxes

def index(src,old=V):
    require(src.is_dir(),'source directory missing')
    known={r['파일명'] for r in csv.DictReader(OLD.open(encoding='utf-8-sig'))}
    require(len(known)==43,'legacy inventory changed')
    paths={x.stem:x for x in old.rglob('*.mp4') if x.stem in known}
    require(set(paths)==known,'need all 43 previous videos to screen overlap')
    candidates=defaultdict(list);labs=defaultdict(set);cache=unpack(src)
    for root in set([src.resolve(),cache.resolve()]):
        for f in root.rglob('*'):
            if not f.is_file():continue
            if f.suffix.lower()=='.mp4' and VIDEO.fullmatch(f.stem) and f.stem not in known:
                candidates[f.stem].append(f.resolve())
            if f.suffix.lower()=='.json' and VIDEO.fullmatch(f.parent.name):
                labs[f.parent.name].add(f.parent.resolve())
    print('1인칭 신규 파일명',len(candidates),'라벨 폴더 일치',len(set(labs)&set(candidates)),flush=True)
    require(candidates,'No new first-person videos found. Check source and training archives.')
    require(set(labs)&set(candidates),'No matching frame labels. Check the TL training archive.')
    seen={};prints={};reasons=Counter();items=[];excluded=[]
    for name,path in sorted(paths.items()):
        seen[sha(path)]=name
        try:prints[name]=probe(path)[2]
        except Exception:reasons['legacy fingerprint unavailable']+=1
    for name,pp in sorted(candidates.items()):
        try:
            path=sorted(pp)[0]
            hv=sha(path)
            require(all(sha(f)==hv for f in pp),'same name different content')
            require(hv not in seen,'exact duplicate')
            require(labs[name],'missing labels')
            ts,size,fp=probe(path)
            bb=labels(path,sorted(labs[name])[0],ts,size)
            near=[key for key,f in prints.items() if similar(fp,f) or similar(f,fp)]
            prints[name]=fp;seen[hv]=name
            items.append(dict(clip=name,path=str(path),sha=hv,size=size,times=ts,boxes=bb,similar=near))
        except Exception as e:
            reason=str(e) if isinstance(e,ValueError) else type(e).__name__
            reasons[reason]+=1;excluded.append([name,reason])
        if (len(items)+len(excluded))%25==0:print('SCAN',len(items)+len(excluded),'/',len(candidates),flush=True)
    require(items,'일치하는 검토 후보가 없습니다. 제외 사유 '+str(dict(reasons)))
    inventory=dict(items=items,excluded=excluded)
    if (ROOT/'inventory.json').exists():
        require(inventory==read(ROOT/'inventory.json'),'inventory differs; choose a new --work directory')
    else:save(ROOT/'inventory.json',inventory)
    print('검토 후보',len(items),'유사 영상 표시',sum(bool(x['similar']) for x in items),'제외 사유',dict(reasons))
    print('검토 완료 전에는 새 사고 건수나 채점 결과로 집계하지 않음.')

def eligible(a,contact):
    require(type(contact)==int and 1<=contact<=len(a['times']),'접촉 프레임 확인')
    end=a['times'][contact-1]
    return [k for k in sorted(a['boxes'],key=int) if 0<end-a['times'][int(k)-1]<=2.0000001]

def validate(a,z):
    require(z.get('sha')==a['sha'],'wrong clip')
    if z.get('exclude'):
        require(isinstance(z['exclude'],str) and z['exclude'].strip(),'제외 사유 필요')
        return
    require(z.get('domain') in ('local','transfer') and z.get('distinct') is True,'도로 유형과 중복 확인 필요')
    slots=eligible(a,z['contact'])
    require(set(slots)==set(z['targets']) and slots,'2초 이내 모든 후보 시점 검토 필요')
    require(any(type(x)==int for x in z['targets'].values()),'유효 시점이 없으면 영상 제외')
    for k,v in z['targets'].items():
        require((type(v)==int and 1<=v<=len(a['boxes'][k])) or v in ('invisible','ambiguous','bad_label'),'대상 번호 또는 사유 필요')

def seal(domain):
    items=[];refs=[]
    inv=read(ROOT/'inventory.json')['items']
    out=ROOT/('sealed_'+domain)
    require(not out.exists(),'sealed output already exists')
    files=[]
    for a in inv:
        review=ROOT/'decisions'/(a['clip']+'.json')
        require(review.exists(),'검토하지 않은 파일이 있습니다. 전체 검토 후 확정하세요.')
        v=read(review);validate(a,v)
        if v.get('exclude') or v['domain']!=domain:continue
        path=Path(a['path'])
        require(sha(path)==a['sha'],'source changed')
        files.append(path)
        for k in eligible(a,v['contact']):
            target=v['targets'][k]
            if type(target)!=int:continue
            cs=[dict(candidate_id=i,bbox_xyxy_px=box) for i,box in enumerate(a['boxes'][k],1)]
            item='extra_'+a['clip']+'_f'+k
            items.append(dict(item_id=item,clip_id=a['clip'],video_relpath='media/'+path.name,
                width=a['size'][0],height=a['size'][1],candidates=cs,candidate_ids=list(range(1,len(cs)+1)),
                decision_time_s=a['times'][int(k)-1],decision_frame_index=int(k)-1))
            refs.append(dict(item_id=item,target_candidate_ids=[target],target_box_xyxy_px=cs[target-1]['bbox_xyxy_px'],
                event_time_s=a['times'][v['contact']-1]))
    require(items,'해당 도로 유형에서 승인한 시점이 없습니다.')
    import tempfile
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        d=Path(temp)/'ready';(d/'media').mkdir(parents=True)
        for path in files:
            try:os.link(path,d/'media'/path.name)
            except OSError:shutil.copyfile(path,d/'media'/path.name)
        save(d/'input_all.json',dict(items=items));save(d/'refs.json',refs)
        save(d/'source.json',dict(domain=domain,inventory=sha(ROOT/'inventory.json'),
            review={a['clip']:sha(ROOT/'decisions'/(a['clip']+'.json')) for a in inv}))
        d.rename(out)
    print('SEALED',domain,len(files),'영상',len(items),'시점',sum(len(t['candidates'])>1 for t in items),'복수 후보 시점')
    print(out)

@lru_cache(maxsize=2)
def preview(file,digest):
    require(sha(Path(file))==digest,'video changed')
    result=[]
    with av.open(file) as video:
        for frame in video.decode(video=0):
            im=frame.to_image()
            im.thumbnail((896,504))
            buf=io.BytesIO();im.save(buf,'JPEG',quality=80)
            result.append('data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode())
    return result

PAGE="""<!DOCTYPE html><html lang="ko"><meta charset="utf-8">
<title>DSIK 사고 영상 검토</title>
<style>body{background:#f5f7fa;color:#17263c;font:16px sans-serif;max-width:960px;margin:22px auto}button,input,select{padding:8px;margin:3px;font-size:15px}button{background:#fff;border:1px solid #c0cddd;border-radius:6px;cursor:pointer}button.primary{background:#175ace;color:#fff}canvas{max-width:100%;display:block;background:#10243c}#bar{width:94%}#warn{color:#9b3814}section{background:white;border-radius:12px;padding:15px}p{line-height:1.5}</style>
<h2>DSIK 접촉 전 보행자 검토</h2>
<button id="back">이전 영상</button><span id="which"></span><button id="next">다음 영상</button>
<p id="warn"></p><canvas id="pic"></canvas>
<input id="bar" type="range" min="1" step="1"><br>
<button id="prevf">이전 프레임</button><button id="play">재생 / 정지</button><button id="nextf">다음 프레임</button>
<output id="time"></output>
<button id="contact" class="primary">현재 프레임을 최초 접촉으로 지정</button>
<section>
<select id="domain"><option value="">도로 유형 선택</option><option value="local">생활도로</option><option value="transfer">기타 도로</option></select>
<label><input type="checkbox" id="distinct">자차 시점이며 다른 영상과 중복되지 않음을 확인</label>
<p id="note">접촉 전 2초 이내의 각 시점마다 실제 접촉한 보행자의 번호를 확인하세요.</p>
<div id="slots"></div>
<button id="approve" class="primary">검토 저장 후 다음</button>
<button id="reject">제외 사유 입력</button></section>
<script>
const $=x=>document.getElementById(x),pic=$('pic'),ctx=pic.getContext('2d'),bar=$('bar');
let n=0,a=null,e=null,answers={},timer,version=0,rev=0;
async function api(url,z){let res=await fetch(url,z?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(z)}:{});if(!res.ok)throw Error(await res.text());return await res.json()}
function stop(){clearInterval(timer);timer=null}
function show(k){if(!a)return;k=Math.min(Math.max(1,k),a.times.length);bar.value=k;
$('time').textContent='프레임 '+k+' / '+a.times[k-1].toFixed(3)+'초';
let img=new Image(),u=++version;
img.onload=()=>{if(version!==u)return;pic.width=img.width;pic.height=img.height;ctx.drawImage(img,0,0);
if(!e||k>=e)return;let sx=pic.width/a.size[0],sy=pic.height/a.size[1];
(a.boxes[k]||[]).forEach(([x,y,w,h],j)=>{ctx.lineWidth=2;ctx.strokeStyle='#ffff33';ctx.strokeRect(x*sx,y*sy,(w-x)*sx,(h-y)*sy);
let l=x*sx,t=Math.max(20,y*sy);ctx.fillStyle='black';ctx.fillRect(l,t-20,24,20);ctx.fillStyle='yellow';ctx.font='bold 16px sans-serif';ctx.fillText(String(j+1),l+2,t-4)})};img.src=a.frames[k-1]}
function render(){let root=$('slots');root.replaceChildren();
$('note').textContent=e?'최초 접촉 프레임 '+e+' / 각 시점을 열고 접촉할 보행자를 고르세요.':'최초 접촉 프레임을 지정하세요.';
if(!e)return;let ks=Object.keys(a.boxes).filter(k=>a.times[e-1]>a.times[k-1]&&a.times[e-1]-a.times[k-1]<=2.0000001).sort((p,q)=>p-q);
ks.forEach(k=>{let b=document.createElement('button');b.textContent=k+'번 프레임 보기';b.onclick=()=>{stop();show(+k)};let sel=document.createElement('select');sel.add(new Option('보행자 선택',''));a.boxes[k].forEach((v,j)=>sel.add(new Option('후보 '+(j+1),String(j+1))));
for(let [v,t] of [['invisible','보이지 않음'],['ambiguous','대상 모호'],['bad_label','라벨 오류']])sel.add(new Option(t,v));
sel.value=String(answers[k]||'');sel.onfocus=()=>{stop();show(+k)};sel.onchange=()=>answers[k]=Number(sel.value)||sel.value;
root.append(b,sel,document.createElement('br'))});
if(!ks.length)$('note').textContent+=' 유효 시점이 없으면 제외 사유를 기록하세요.'}
async function load(i){stop();let tag=++rev;version++;a=null;pic.width=1;$('slots').replaceChildren();$('warn').textContent='불러오는 중';
try{let d=await api('item/'+i);if(tag!==rev)return;if(d.done){n=d.total;$('warn').textContent='검토 완료. 이전 영상 버튼으로 다시 확인하거나 터미널에서 Ctrl+C 후 실험을 시작하세요.';return}
n=d.index;a=d;e=d.old.contact||null;answers=d.old.targets||{};$('domain').value=d.old.domain||'';$('distinct').checked=!!d.old.distinct;
$('which').textContent=(n+1)+' / '+d.total+'  '+d.clip+'   저장 '+d.count+'건';
$('warn').textContent=(d.old.exclude?'제외 사유 '+d.old.exclude+'  ':'')+(d.similar.length?'유사 영상 확인 필요 '+d.similar.join(', '):'');bar.max=a.times.length;render();show(e||1)
}catch(e){$('warn').textContent=e.message}}
async function commit(z){stop();if(!a)return;
try{let x=await api('save/'+n,{...z,sha:a.sha});load(x.next)}catch(err){alert(err.message)}}
bar.oninput=()=>{stop();show(+bar.value)};
$('prevf').onclick=()=>{stop();show(+bar.value-1)};$('nextf').onclick=()=>{stop();show(+bar.value+1)};
$('play').onclick=()=>{if(timer){stop();return}if(!a)return;if(bar.value===bar.max)show(1);timer=setInterval(()=>+bar.value>=+bar.max?stop():show(+bar.value+1),100)};
$('back').onclick=()=>load(Math.max(n-1,0));$('next').onclick=()=>{if(a)load(Math.min(n+1,a.total-1))};
$('contact').onclick=()=>{if(!a)return;stop();e=+bar.value;answers={};render()};
$('approve').onclick=()=>commit({contact:e,domain:$('domain').value,targets:answers,distinct:$('distinct').checked});
$('reject').onclick=()=>{let r=prompt('제외 사유를 입력하세요');if(r&&r.trim())commit({exclude:r.trim()})};
load(-1);
</script></html>"""

def review(port):
    items=read(ROOT/'inventory.json')['items']
    require(items,'no videos to review')
    require(not any(ROOT.glob('sealed_*')),'이미 확정된 검토 목록입니다.')
    prefix='/'+secrets.token_urlsafe(24)+'/'
    def path(a):return ROOT/'decisions'/(a['clip']+'.json')
    def next_item():return next((i for i,a in enumerate(items) if not path(a).exists()),-1)
    class Web(BaseHTTPRequestHandler):
        def log_message(self,*_):pass
        def send(self,code,body,typ='application/json'):
            payload=body.encode() if isinstance(body,str) else json.dumps(body,ensure_ascii=False).encode()
            self.send_response(code);self.send_header('Content-Type',typ+'; charset=utf-8')
            self.send_header('Content-Length',str(len(payload)))
            self.send_header('Cache-Control','no-store');self.send_header('Referrer-Policy','no-referrer')
            self.send_header('X-Frame-Options','DENY');self.end_headers();self.wfile.write(payload)
        def do_GET(self):
            if self.path==prefix:return self.send(200,PAGE,'text/html')
            if not self.path.startswith(prefix+'item/'):return self.send(404,'not found')
            try:
                i=int(self.path.split('/')[-1])
                if i==-1:i=next_item()
                if i<0:return self.send(200,dict(done=True,total=len(items)))
                a=items[i];frames=preview(a['path'],a['sha'])
                require(len(frames)==len(a['times']),'frame mismatch')
                self.send(200,dict({k:v for k,v in a.items() if k!='path'},frames=frames,index=i,
                    total=len(items),count=sum(path(t).exists() for t in items),old=read(path(a)) if path(a).exists() else {}))
            except Exception as e:self.send(400,str(e))
        def do_POST(self):
            if not self.path.startswith(prefix+'save/') or self.headers.get('Content-Type')!='application/json':
                return self.send(403,'forbidden')
            try:
                require(not any(ROOT.glob('sealed_*')),'이미 확정된 검토 목록입니다.')
                i=int(self.path.split('/')[-1]);require(0<=i<len(items),'invalid index');a=items[i]
                length=int(self.headers['Content-Length']);require(0<length<65536,'bad size')
                z=json.loads(self.rfile.read(length));validate(a,z)
                save(path(a),z);self.send(200,dict(next=next_item()))
            except Exception as e:self.send(400,str(e))
    with HTTPServer(('127.0.0.1',port),Web) as server:
        print('VS Code Ports에서 이 포트를 비공개로 전달하세요. 링크를 공유하지 마세요.')
        print('http://127.0.0.1:'+str(port)+prefix,flush=True)
        server.serve_forever()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['index','review','seal'])
    p.add_argument('--source',type=Path,default=BASE/'training')
    p.add_argument('--work',type=Path,default=ROOT)
    p.add_argument('--port',type=int,default=8787)
    p.add_argument('--domain',choices=['local','transfer'],default='local')
    args=p.parse_args();ROOT=args.work.resolve()
    if args.action=='index':index(args.source)
    elif args.action=='review':review(args.port)
    else:seal(args.domain)
