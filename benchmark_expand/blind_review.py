"""Independent, prediction-free review. Consensus is entered by the reviewers."""
from .expand_validation import *
TEMPLATE="""<!doctype html><meta charset=utf-8><title>생활도로 독립 검토</title>
<style>body{max-width:1050px;margin:auto;font:17px/1.6 sans-serif}button,select,input{font:inherit;margin:4px;padding:4px}img{width:100%;max-height:54vh;object-fit:contain}</style>
<h2>생활도로 독립 검토</h2>검토자 <input id="who"> <button onclick="save()">JSON 저장</button> 이어서 열기 <input type=file id="file">
<p>R1 진행 영역 접지 · R2 도로로 이어지는 연결부 · R3 전방 또는 측방의 물리적 가림. 각 항목에 P 있음, A 없음, U 근거 불충분. 진행 방향을 정하기 어려우면 보류. 제외와 보류는 사유 필수. 중간 저장 가능.</p>
<div id="status"></div><img id="pic"><div id="form"></div><button onclick="move(-1)">이전</button><button onclick="move(1)">다음</button><button onclick="todo()">미완료 찾기</button>
<script>const data=DATA,el=x=>document.getElementById(x);let i=0,a={};
function ready(v){return v&&(v.decision==='keep'?v.R1&&v.R2&&v.R3:['hold','exclude'].includes(v.decision)&&v.reason?.trim())}
function show(){let [id,pic]=data[i],v=a[id]??={decision:'keep'};el('pic').src='data:image/jpeg;base64,'+pic;el('status').textContent=(i+1)+' / '+data.length+'   완료 '+Object.values(a).filter(ready).length;el('form').replaceChildren();
for(let k of ['R1','R2','R3','decision','reason']){let s=document.createElement(k==='reason'?'input':'select');if(k!=='reason')for(let x of k==='decision'?['keep','hold','exclude']:['','P','A','U'])s.add(new Option(x,x));s.value=v[k]||'';s.oninput=()=>v[k]=s.value;el('form').append(k,s)}}
function move(n){i=Math.min(data.length-1,Math.max(0,i+n));show()}
function todo(){let n=data.findIndex(([id])=>!ready(a[id]));if(n<0)return alert('검토 완료. JSON을 저장하세요.');i=n;show()}
function save(){let reviewer=el('who').value.trim();if(!reviewer)return alert('검토자 이름 입력');let t=document.createElement('a');t.href=URL.createObjectURL(new Blob([JSON.stringify({reviewer,answers:a})]));t.download='review120.json';t.click()}
el('file').onchange=async e=>{let p=JSON.parse(await e.target.files[0].text());if(Object.keys(p.answers).some(k=>!data.some(x=>x[0]===k)))return alert('다른 묶음');a=p.answers;el('who').value=p.reviewer;show()};
document.onkeydown=e=>{if(e.target.tagName==='INPUT')return;if(e.key==='ArrowRight')move(1);if(e.key==='ArrowLeft')move(-1)};show()</script>"""
def make(o):
    with zipfile.ZipFile(o/'Photos120.zip') as z:
        ds=[[r['item_id'],base64.b64encode(z.read(f'{j:03}.jpg')).decode()] for j,r in enumerate(json.loads(z.read('index.json')),1)]
    (o/'Blind120.html').write_text(TEMPLATE.replace('DATA',dump(ds)),encoding='utf8')
def compare(o,a,b):
    if not a['reviewer'].strip() or not b['reviewer'].strip() or a['reviewer']==b['reviewer']:raise ValueError('distinct reviewers required')
    ids=[r['item_id'] for r in read(o/'new120.json')]
    for p in [a,b]:
        if set(p['answers'])!=set(ids):raise ValueError('incomplete coverage')
        for v in p['answers'].values():
            if v['decision']=='keep':
                if any(v.get(k) not in ['P','A','U'] for k in ('R1','R2','R3')):raise ValueError('missing relation')
            elif v['decision'] not in ('hold','exclude') or not v.get('reason','').strip():raise ValueError('missing reason')
    diffs=[];summary=[]
    for k in ('decision','R1','R2','R3'):
        pairs=[]
        for j,i in enumerate(ids,1):
            x,y=a['answers'][i],b['answers'][i]
            if k!='decision' and (x['decision'],y['decision'])!=('keep','keep'):continue
            pairs.append((x[k],y[k]))
            if x[k]!=y[k]:diffs.append(dict(number=j,item=i,field=k,first=x[k],second=y[k]))
        n=len(pairs)
        if not n:continue
        p=sum(u==v for u,v in pairs)/n
        x=Counter(u for u,v in pairs);y=Counter(v for u,v in pairs)
        e=sum(x[t]*y[t] for t in x)/n**2
        summary.append(dict(field=k,n=n,agreement=p,kappa=(p-e)/(1-e) if e<1 else None))
    write(o/'agreement.json',dict(results=summary,disagreements=diffs))
if __name__=='__main__':
    if len(sys.argv)==1:make(OUT)
    else:compare(OUT,read(Path(sys.argv[1])),read(Path(sys.argv[2])))
