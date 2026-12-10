from .recover99 import *
root,review,out=map(Path,sys.argv[1:])
from benchmark_expand.attention import iou
import html
ds=json.JSONDecoder().raw_decode(review.read_text().split('const data=',1)[1])[0]
images={d['id']:(j,d) for j,d in enumerate(ds,1)}
res=[];pages=[];samples=set()
for f in sorted(root.glob('*/sealed/runs/a/*/ext*.json')):
 j,d=images[f.stem];arm=f.parent.name
 raw=read(f);objs=json.loads(raw['output_text'])['objects']
 svg='';kinds=set()
 for ob in objs:
  k='box_2d' if 'box_2d' in ob else 'box';v=ob[k]
  if not all(type(x)==int and 0<=x<=1000 for x in v) or max(v)<=1:continue
  refs=[o['box'] for o in d['objects'] if o['category']==ob['class']]
  z=dict(review=j,arm=arm,key=k,cls=ob['class'],refs=len(refs))
  kinds.add(k)
  for name,b,color in [('yx',[v[1],v[0],v[3],v[2]],'#ff9800'),('xy',v,'#03e6ff')]:
   z[name]=round(max([iou([t/1000 for t in b],r) for r in refs] or [0]),5)
   x,y,u,w=b;svg+=f'<rect x="{x}" y="{y}" width="{u-x}" height="{w-y}" fill="none" stroke="{color}" stroke-width="3"/>'
  res.append(z)
 if svg:
  pages.append(f'<details><summary>{j:03} · {arm} · {", ".join(sorted(kinds))}</summary><svg viewBox="0 0 1000 1000" preserveAspectRatio="none" style="width:100%;aspect-ratio:16/9"><image width="1000" height="1000" preserveAspectRatio="none" href="data:image/jpeg;base64,{d["image"]}"/>{svg}</svg><pre>{html.escape(raw["output_text"])}</pre></details>')
csvout(out/'axis.csv',res)
(out/'CoordinateCheck.html').write_text('<meta charset="utf-8"><style>body{max-width:950px;margin:auto;font:18px/1.8 sans-serif}pre{white-space:pre-wrap}summary{cursor:pointer}</style><h2>Gemma 4 정수 좌표 순서 비교</h2>주황은 Y부터, 하늘색은 X부터 읽은 결과입니다. 둘 다 1000으로 나눴습니다. 아래 번호를 누르면 사진과 원문이 열립니다. 이미 정규화된 소수 좌표는 표시에서 제외했습니다.'+''.join(pages))
for k in ['box','box_2d']:
 for arm in ['compact','zoom']:
  s=[z for z in res if z['key']==k and z['arm']==arm];print(k,arm,len(s),sum(bool(z['refs']) for z in s),[sum(z[t]>=.5 for z in s) for t in ('yx','xy')])
print(len(pages))
