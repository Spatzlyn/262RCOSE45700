"""Local review of fixed blocks of new Track 2 candidates. No model outputs enter review.
A batch number always addresses the same files. Review every file in a block,
including exclusions, before running that block. Keep road types separate.
"""
import argparse,fcntl,hashlib,os,subprocess,sys
from collections import defaultdict
import dsik_t2_intake as intake
import dsik_track2 as d
from dsik_t2_audit import audit,summarize
from dsik_t2_source import marked,freeze

BASE=d.BASE
IN=BASE/'intake'
ROOT=BASE/'review_batches_v1'
SIZE=25
os.umask(0o077)

def blocks(items):
    # Stable order independent of results, reference labels, and review outcome.
    order=sorted(items,key=lambda x:hashlib.sha256(('DSIK-review-v1/'+x['clip']).encode()).digest())
    neighbours=defaultdict(set)
    for a in order:
        for n in a['similar']:
            neighbours[a['clip']].add(n)
            neighbours[n].add(a['clip'])
    return [[dict(a,similar=sorted(neighbours[a['clip']])) for a in order[i:i+SIZE]] for i in range(0,len(order),SIZE)]

def batch(n):
    groups=blocks(d.read(IN/'inventory.json')['items'])
    d.require(1<=n<=len(groups),'잘못된 묶음 번호')
    folder=ROOT/f'batch{n:03}'
    folder.mkdir(parents=True,exist_ok=True)
    items=groups[n-1]
    enriched=[dict(a,marks=marked(a,IN/'cache')) for a in items]
    freeze(folder/'inventory.json',dict(items=enriched))
    intake.ROOT=folder
    print('검토 묶음',n,'/',len(groups),'영상',len(items),'저장',len(list((folder/'decisions').glob('*.json'))))
    return folder,items

def page(n):
    html=intake.PAGE
    def swap(src,dst):
        nonlocal html
        d.require(html.count(src)==1,'base review UI changed')
        html=html.replace(src,dst)
    swap('<h2>DSIK 접촉 전 보행자 검토</h2>',f'<h2>DSIK 접촉 전 보행자 검토 &nbsp; / &nbsp; {n}번째 묶음</h2>'
         '<p>왼쪽과 오른쪽 방향키로 한 프레임씩 이동하세요. 최초 접촉이 불명확하거나 동일 사고가 이미 포함되어 있으면 제외 사유를 남겨 주세요.</p>'
         '<p>주황색은 AI Hub가 표시한 사고 보행자 후보예요. 실제 접촉과 각 시점의 위치를 직접 대조하세요.</p>')
    swap("if(!e||k>=e)return;", "if(e&&k>=e)return;")
    swap("ctx.strokeStyle='#ffff33'", "ctx.strokeStyle=a.marks[k]===j+1?'#ff8032':'#ffff33'")
    swap("bar.max=a.times.length;render();show(e||1)",
         "bar.max=a.times.length;render();let start=Number(Object.keys(a.marks)[0]||1);show(e||Math.max(1,start-5))")
    swap("answers={};render()","answers={};for(let k of Object.keys(a.marks)){let gap=a.times[e-1]-a.times[k-1];if(gap>0&&gap<=2.0000001)answers[k]=a.marks[k]}render()")
    swap("root.append(b,sel,document.createElement('br'))",
         """let hint=document.createElement('span');hint.textContent=a.marks[k]?'원천 라벨 제안 '+a.marks[k]:'직접 확인 필요';
let thumb=document.createElement('canvas');thumb.width=300;thumb.height=Math.round(300*a.size[1]/a.size[0]);
thumb.style.cursor='pointer';thumb.onclick=b.onclick;
let img=new Image(),sc=300/a.size[0],ctx=thumb.getContext('2d'),local=a;
let draw=()=>{ctx.drawImage(img,0,0,thumb.width,thumb.height);local.boxes[k].forEach(([x,y,x2,y2],j)=>{
ctx.strokeStyle=Number(sel.value)===j+1?'#ff8032':'#ffff33';ctx.lineWidth=2;ctx.strokeRect(x*sc,y*sc,(x2-x)*sc,(y2-y)*sc);
ctx.fillStyle=ctx.strokeStyle;ctx.font='bold 14px sans-serif';ctx.fillText(String(j+1),x*sc,Math.max(14,y*sc-2))})};
img.onload=draw;img.src=a.frames[k-1];sel.addEventListener('change',()=>{if(img.complete)draw()});
root.append(thumb,b,sel,hint,document.createElement('br'))""")
    swap('<button id="approve"', '<label><input type="checkbox" id="confirmed">현재 접촉 프레임과 각 시점의 대상 및 위치를 직접 대조함</label><br><button id="approve"')
    swap('function render(){',"""function render(){$('confirmed').checked=false;""")
    swap("sel.onchange=()=>answers[k]=Number(sel.value)||sel.value;", "sel.onchange=()=>{answers[k]=Number(sel.value)||sel.value;$('confirmed').checked=false};")
    swap("$('approve').onclick=()=>commit({contact:e,", """$('approve').onclick=()=>!$('confirmed').checked?alert('시점별 보행자와 위치를 확인해 주세요.'):commit({verified:true,contact:e,""")
    swap("load(-1);", """document.addEventListener('keydown',evt=>{if(!a||['INPUT','SELECT','TEXTAREA'].includes(evt.target.tagName))return;
if(['ArrowLeft','ArrowRight'].includes(evt.key)){evt.preventDefault();stop();show(+bar.value+(evt.key==='ArrowRight'?1:-1))}});
load(-1);""")
    return html

def evaluate(folder,domain):
    sealed=folder/('sealed_'+domain)
    if not sealed.exists():
        for a in d.read(folder/'inventory.json')['items']:
            path=folder/'decisions'/(a['clip']+'.json')
            d.require(path.exists(),'묶음 안에 미검토 영상이 있어요.')
            z=d.read(path)
            d.require(z.get('exclude') or z.get('verified') is True,'사람의 확인 필요')
        intake.seal(domain)
    rows=d.records(sealed)
    dst=folder/('scores_'+domain)
    dst.mkdir(exist_ok=True)
    with (BASE/'device.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        d.check(rows,dst)
        for m in d.MODELS:
            subprocess.run([sys.executable,'-u',str(d.P),'worker','--model',m,'--extra',str(sealed),'--out',str(dst)],check=True)
        raw,rules,digest=audit(dst,rows)
        stats=summarize(raw)
        d.save(dst/'reviewed_metrics.json',dict(domain=domain,frames=len(rows),rules=rules,hash=digest,summary=stats,detail=raw))
        print('검수 확정',domain,'영상',len({x['clip'] for x in raw}),'시점',len(rows))
        for z in stats:
            if z['subset'] in ('all','multiple'):
                print(z['model'],z['arm'],z['subset'],'시점',z['n'],'선택',z['select_n'],'위치',z['loc50_n'],'동시',z['joint_n'],'IoU',round(z['iou'],3))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['review','local','transfer','status'])
    p.add_argument('number',type=int,nargs='?',default=1)
    p.add_argument('--port',type=int,default=8787)
    args=p.parse_args()
    folder,items=batch(args.number)
    if args.action=='review':
        intake.PAGE=page(args.number)
        intake.review(args.port)
    elif args.action!='status':evaluate(folder,args.action)