"""Private shortlist only. A source mark does not establish contact or eligibility."""
import argparse
import csv
import json
import sys
from pathlib import Path
from pack_track2_review import LABEL

p=argparse.ArgumentParser()
p.add_argument('--manifest',type=Path,help='Optional private review pack manifest instead of AWS inventory')
a=p.parse_args()


def clips():
    if a.manifest:
        yield from json.loads(a.manifest.read_text())
        return
    with open('video_inventory.csv',encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            frames=[]
            for path in sorted((LABEL/r['video']).glob('*.json')):
                d=json.loads(path.read_text(encoding='utf-8-sig'))
                frames.append(dict(frame=d['sequence_frame_number'],people=[o for o in d['objects'] if o['category']=='pedestrian']))
            if len(frames)!=int(r['labels']):
                raise ValueError(r['video'])
            yield dict(clip=r['video'],frames=frames)


with Path(__file__).with_name('track2_visual_43.csv').open(encoding='utf-8-sig') as f:
    prior={r['파일명']:r for r in csv.DictReader(f)}
w=csv.writer(sys.stdout)
w.writerow(['clip','frame','people','bottom_gap_px','previous_screen','incident','needs_review'])
for c in clips():
    old=prior.get(c['clip'],{})
    for r in c['frames']:
        people=r['people']
        marked=[o for o in people if o.get('isObjectA') is True]
        if len(people)<2 or len(marked)!=1:
            continue
        def bottom(o):
            return o['bbox'][1]+o['bbox'][3]
        gap=max(map(bottom,people))-bottom(marked[0])
        if gap>0:
            w.writerow([c['clip'],r['frame'],len(people),gap,old.get('화면 검토'),old.get('동일 사고 묶음'),'road,identity,visibility,0<contact-t<=2s'])
