"""Read-only replay. Input is the directory containing the private result ZIPs."""
import csv,json,sys,zipfile
from collections import Counter,defaultdict
from pathlib import Path
from statistics import mean,median
from benchmark_expand.improve_photo import inspect
from benchmark_expand.validation.verify_dev import unwrap,box,iou

def validate(a):
    # Only remove a complete outer fence. No changes to classes, states or numbers.
    clean=unwrap(a.get('output_text') or '')
    ok,states,errors=inspect(dict(a,output_text=clean))
    return dict(valid=ok,states=states,errors=errors,
                example_box=bool(ok and any(x['box']==[.2,.3,.4,.7] for x in json.loads(clean)['objects'])),
                parsed=json.loads(clean) if ok else None)

def photos(z,cohort,m):
    d='photo_runs/'+cohort+'/'+m+'/'
    truth=defaultdict(dict)
    for r in csv.DictReader(z.read(d+'details.csv').decode('utf-8-sig').splitlines()):
        if r['arm']=='revised':truth[r['item']][r['relation']]=r['truth']
    result={}
    for policy in ['first','retry_raw_failure','retry_after_unwrap']:
        q=Counter();counts=Counter();r1=Counter()
        for i,t in truth.items():
            def get(n):return json.loads(z.read(d+'revised/'+i+'.'+str(n)+'.json'))
            a=get(1)
            retry=(policy=='retry_raw_failure' and not inspect(a)[0]) or (policy=='retry_after_unwrap' and not validate(a)['valid'])
            if retry:a=get(2)
            v=validate(a);p=v['states']
            q.update(dict(n=1,retries=int(retry),valid=int(v['valid']),example=int(v['example_box']),
                          strict_hits=int(v['valid'])*sum(p.get(k)==t[k] for k in t)))
            r1[t['R1']+'>'+p.get('R1','?')]+=1
            if v['valid']:counts.update(tuple(x['box']) for x in v['parsed']['objects'])
        q['most_common_box_occurrences']=max(counts.values(),default=0)
        result[policy]=dict(q,R1=r1)
    return result

def diagnostic(v):
    ins=json.loads(v.read('new_video/input_all.json'))['items']
    refs={r['item_id']:r for r in json.loads(v.read('new_video/refs.json'))}
    report={}
    for arm in ['single','history']:
        sizes=[];shift=[];times=[];counts=Counter()
        for t in ins:
            i=t['item_id'];gt=refs[i]['target_box_xyxy_px']
            a=json.loads(v.read('video_runs/new_video/'+arm+'/'+i+'/box1.json'))
            times.append(len(a['audit']['frame_indices']))
            b,status=box(a['raw'],t);counts[status]+=1
            if b is None:continue
            x,y,X,Y=b;l,h,L,H=gt
            sizes.append((X-x)*(Y-y)/((L-l)*(H-h)))
            shift.append((((X+x-L-l)/(2*(L-l)))**2+((Y+y-H-h)/(2*(H-h)))**2)**.5)
            counts['center_in_gt']+=int(l<=(X+x)/2<=L and h<=(Y+y)/2<=H)
            counts['overlap']+=int(iou(b,gt)>0)
            counts['iou50']+=int(iou(b,gt)>=.5)
        report[arm]=dict(counts,frames=[min(times),max(times)],median_area_ratio=median(sizes),
                         median_center_offset_gt_units=median(shift))
    return report

if __name__=='__main__':
    root=Path(sys.argv[1]);res={}
    for cohort,name in [('dev99','dev'),('new120','scorephotos')]:
        with zipfile.ZipFile(root/(name+'_results.zip')) as z:
            res[cohort]={m:photos(z,cohort,m) for m in 'ab'}
    with zipfile.ZipFile(root/'newvideos_results.zip') as z:res['transfer']=diagnostic(z)
    print(json.dumps(res,indent=2))
