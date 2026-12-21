"""Apply each global coordinate hypothesis to every original answer. No best-of per sample."""
from .improve_video import *
def compare(root):
    refs={x['item_id']:x for x in rows(root/'store/track2/references.jsonl')}
    scores=[]
    for t in read(root/'input_all.json')['items']:
        i=t['item_id'];gt=refs[i]['target_box_xyxy_px'];w,h=t['width'],t['height']
        for arm in ['single','history']:
            f=root/arm/i/'box_raw.txt'
            try:o=json.loads(re.sub(r'^```(?:json)?\s*|\s*```$','',f.read_text().strip()),object_pairs_hook=unique)
            except (ValueError,OSError):o={}
            v=o.get('bbox_xyxy')
            for mode in ['pixel_unwrapped','xy1000','yx1000']:
                b=v if mode=='pixel_unwrapped' else convert(v,w,h,mode=='yx1000')
                valid=bool(b and 0<=b[0]<b[2]<=w and 0<=b[1]<b[3]<=h)
                u=iou(b,gt) if valid else 0.
                scores.append(dict(clip=t['clip_id'],item=i,arm=arm,mode=mode,valid=int(valid),iou=u,hit=int(u>=.5)))
    return scores
if __name__=='__main__':
    ls=compare(Path(sys.argv[1]));csvout(Path(sys.argv[2]),ls)
    for arm in ['single','history']:
        for m in ['pixel_unwrapped','xy1000','yx1000']:
            t=[x for x in ls if x['arm']==arm and x['mode']==m]
            print(arm,m,sum(x['hit'] for x in t),len(t),round(mean(x['iou'] for x in t),3))
