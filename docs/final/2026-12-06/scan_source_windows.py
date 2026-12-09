"""Read-only scan of all source labels, including frames omitted by isObjectA.
Run from the repository root on team AWS. No target inference or GT edits.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CONTACT = {'160630':62, '180227':74, '181002':None, '190430':122}


def scan(manifest, root, existing):
    for clip in manifest['candidates']:
        key = clip['clip_id'].split('_')[2]
        contact = CONTACT[key]
        files = sorted((root / clip['frame_labels_dir']).glob('*.json'))
        if len(files) != clip['frame_label_count']:
            raise ValueError(f"{key}: expected {clip['frame_label_count']} labels, found {len(files)}")
        seen = set()
        for path in files:
            row = json.loads(path.read_text(encoding='utf-8-sig'))
            frame = row['sequence_frame_number']
            if type(frame) is not int or not 1 <= frame <= 150 or frame in seen:
                raise ValueError(f'{key}: invalid/duplicate frame {frame}')
            seen.add(frame)
            people = [o for o in row['objects'] if o['category']=='pedestrian']
            marked = sum(bool(o.get('isObjectA')) for o in people)
            delta = None if contact is None else contact-frame
            status = ('unknown_contact' if delta is None else 'after_or_at' if delta<=0
                      else 'too_early' if delta>30 else 'ambiguous_person' if key=='180227'
                      else 'verify_visible_target')
            yield [key,frame,delta,status,len(people),marked,int((key,frame) in existing)]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path)
    a = p.parse_args()
    manifest = json.loads((ROOT/'data_handoff/track2/source_manifest.json').read_text())
    items = (ROOT/'backend/store/track2/items.jsonl').read_text().splitlines()
    existing = {(i['clip_id'].split('_')[2],i['label_frame']) for i in map(json.loads,items)}
    rows = sorted(scan(manifest,a.root or Path(manifest['aws_root']),existing))
    out = csv.writer(sys.stdout,lineterminator='\n')
    out.writerow(['clip','frame','frames_until_contact','screen','pedestrians','marked','already_registered'])
    out.writerows(rows)


if __name__=='__main__':
    main()
