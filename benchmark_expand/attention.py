"""Post-run descriptive localization check. Never feed priority references to generation."""
from .build import read, csvout, Path
import sys

def iou(a,b):
    x,y,u,v=a
    l,t,r,s=b
    z=max(0,min(u,r)-max(x,l))*max(0,min(v,s)-max(y,t))
    return z/((u-x)*(v-y)+(r-l)*(s-t)-z)

def match(refs,preds):
    # Choose most same-class matches at IoU >= .50, then largest total overlap.
    # Each prediction and reference can occur at most once.
    dp={0:(0.,{})}
    for pred in preds:
        for mask,(total,pairs) in list(dp.items()):
            for j,ref in enumerate(refs):
                if mask&(1<<j) or ref['category']!=pred['class']:continue
                v=iou(ref['box'],pred['bbox_xyxy_norm'])
                m=mask|(1<<j)
                if v>=.5 and total+v>dp.get(m,(-1,))[0]:
                    dp[m]=(total+v,{**pairs,j:(pred['object_id'],v)})
    return max(dp.values(),key=lambda t:(len(t[1]),t[0]))[1]

def report(root,parse):
    answers=read(root/'human.json')['answers']
    result=[]
    for name in ('base50','contrast50'):
        f=root/name/'sealed'
        if not f.exists():continue
        for item in read(f/'inputs.json')['items']:
            i=item['item_id']
            a=answers[i].get('attention')
            if not a:continue
            for model in 'ab':
                for arm in ('compact','zoom'):
                    raw=read(f/'runs'/model/arm/(i+'.json'))
                    if raw['item_id']!=i or raw['input_sha256']!=item['image_sha256']:raise ValueError(i)
                    valid,_,pred,_=parse(i,raw,False)
                    pairs=match(a['objects'],pred) if valid else {}
                    for j,r in enumerate(a['objects']):
                        pid,v=pairs.get(j,('',''))
                        result.append(dict(item=i,scene=a['title'],model=model,arm=arm,
                            role='priority' if r['id'] in a['priority'] else 'retained',
                            source_id=r['id'],target=r['description'],prediction_id=pid,iou=v,
                            status='invalid_response' if not valid else 'listed' if j in pairs else 'not_listed'))
    if result:csvout(root/'attention_coverage.csv',result)
    return result

if __name__=='__main__':
    from ai_model.track1.followup import interpret
    print('Supplementary rows',len(report(Path(sys.argv[1]),interpret)))
