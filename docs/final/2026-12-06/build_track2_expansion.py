"""Build a separate Track 2 store. Never edits the original store or invokes a GPU."""
import argparse,json,zipfile,hashlib
from pathlib import Path

WINDOW={'170913':(29,35),'170111':(74,79),'160908':(62,65),'200709':(97,104),
        '190407':(109,115),'190319':(74,79),'191214':(71,76),'160630':(62,62),'190430':(122,122)}
VIDEO='원천데이터_231108_add/VS_차대보행자_영상_횡단보도없음/'
def dump(v):return json.dumps(v,ensure_ascii=False)
def write(p,rows):p.write_text(''.join(dump(x)+'\n' for x in rows),encoding='utf8')
def build(man,dec,out):
    items=[];refs=[];runs=[];audit=[]
    human=dec is not None
    if human:
        name=dec['reviewer'].strip()
        if not name or set(dec['clips'])!={m['video'][:6] for m in man}:raise ValueError('Reviewer or clip set missing')
        ver='t2-review-'+hashlib.sha256(dump(dec).encode()).hexdigest()[:12]
    for m in man:
        k=m['video'][:6];clip=m['clip'];s=m['stream']
        if k!=clip.split('_')[2] or s['avg_frame_rate']!='15/1' or int(s['nb_read_frames'])!=150:raise ValueError(k)
        if human:
            q=dec['clips'][k]
            if q['status']!='use':continue
            e=q['event']
            if type(e)!=int or not 1<=e<=150:raise ValueError('Invalid contact '+k)
            lo=hi=e
        elif k in WINDOW:lo,hi=WINDOW[k]
        else:continue
        start=len(items)
        for row in sorted(m['frames'],key=lambda r:r['frame']):
            f=row['frame']
            if not hi-30<=f<lo:continue
            people=sorted(row['people'],key=lambda o:(o['bbox'][0]+o['bbox'][2]/2,o['bbox'][1]))
            marked=[j for j,o in enumerate(people,1) if o['isObjectA']]
            tid=q['targets'].get(str(f),0) if human else (marked[0] if len(marked)==1 else 0)
            if not tid:continue
            if type(tid)!=int or not 1<=tid<=len(people):raise ValueError((k,f,tid))
            cs=[]
            for j,o in enumerate(people,1):
                x,y,w,h=o['bbox']
                if not (0<=x<x+w<=s['width'] and 0<=y<y+h<=s['height']):raise ValueError((k,f,j))
                cs.append(dict(candidate_id=j,bbox_xyxy_px=[x,y,x+w,y+h],source='aihub_frame_label'))
            iid='t2_'+'_'.join(clip.split('_')[j] for j in (2,4,5))+f'_f{f:03d}'
            common=dict(item_id=iid,clip_id=clip,video_relpath=VIDEO+clip+'.mp4',decision_time_s=round((f-1)/15,6),
                        decision_frame_index=f-1,candidates=cs,width=s['width'],height=s['height'])
            items.append(dict(**common,track='track2',data_kind='real',source_group_id=clip,fps=15,n_frames=150,
                              duration_s=10.0,label_frame=f,candidate_order='left_to_right_by_box_center',
                              frame_url_available=False,input_rule='Only decoded frames through decision_frame_index'))
            refs.append(dict(item_id=iid,track='track2',annotation_status='Draft',reference_version='t2-expansion-draft',
                event_time_s=None,event_time_status='Missing',horizon_s=2.0,target_candidate_ids=[tid],n_targets=1,
                target_visible=True,target_box_xyxy_px=cs[tid-1]['bbox_xyxy_px'],target_source='proposal',reviewers=[]))
            runs.append(dict(**common,candidate_ids=list(range(1,len(cs)+1)),numbered_image=None))
            audit.append(dict(item_id=iid,people=len(cs),marked=marked,selected=tid))
        if human and start==len(items):raise ValueError('No usable target '+k)
    if not items or len({i['item_id'] for i in items})!=len(items):raise ValueError('Empty or duplicate items')
    out.mkdir(parents=True,exist_ok=False)
    store=out/'store'/'track2';store.mkdir(parents=True)
    write(store/'items.jsonl',items);write(store/'references.jsonl',refs);write(out/'private_audit.jsonl',audit)
    for label,rows in [('all',runs),('new',[r for r in runs if r['clip_id'].split('_')[2] not in ('160630','190430')])]:
        (out/('input_'+label+'.json')).write_text(dump(dict(items=rows)),encoding='utf8')
    if human:
        reviews=[]
        for clip in sorted({i['clip_id'] for i in items}):
            q=dec['clips'][clip.split('_')[2]]
            overrides={a['item_id']:dict(target_source='human-reviewed candidate assignment',target_review_note=q.get('note',''))
                       for a,i in zip(audit,items) if i['clip_id']==clip}
            reviews.append(dict(clip_id=clip,reviewers=[name],reference_version=ver,event_frame=q['event'],
                 event_time_status='Reviewed',targets_confirmed=True,horizon_s=2.0,exclude_items=[],target_overrides=overrides))
        write(out/'review.jsonl',reviews)
        (out/'decisions.json').write_text(dump(dec),encoding='utf8')
    print('Draft store:',out,'items:',len(items),'multiple candidates:',sum(a['people']>1 for a in audit))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path);p.add_argument('output',type=Path);p.add_argument('--decisions',type=Path)
    a=p.parse_args()
    with zipfile.ZipFile(a.archive) as z:man=json.loads(z.read('manifest.json'))
    build(man,json.loads(a.decisions.read_text(encoding='utf-8-sig')) if a.decisions else None,a.output)
