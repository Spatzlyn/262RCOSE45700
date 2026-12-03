"""Build a metadata-only, deterministic split proposal on the private AI Hub server.

No Pilot-group reuse, no Test freeze, no raw images or source labels copied.
One image per recording group by default. Run the proposal locally on AWS.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path, PurePosixPath
import random
import re

from backend.scorer.v11.contract import VERSION, FIELDS
from backend.scorer.quality import leak_check

RECORDING = re.compile(r'^(\d{6}_\d{6})_[KV](?:\(\d+\))?$')


def recording_key(value):
    """Conservatively join segment and camera variants of one recording timestamp."""
    match = RECORDING.fullmatch(value)
    if not match:
        raise ValueError('unrecognized recording group: '+repr(value))
    return match.group(1)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def write_jsonl(path, rows):
    path.write_text(''.join(json.dumps(row, ensure_ascii=False)+'\n' for row in rows), encoding='utf-8')


def source_metadata(label_path, image_name):
    data = json.loads(label_path.read_text(encoding='utf-8-sig'))
    if data.get('png_filename') != image_name or len(data.get('images', [])) != 1:
        raise ValueError('label/image name mismatch')
    meta = data['images'][0]
    parts = PurePosixPath(meta['file_name'].replace('\\', '/')).parts
    if len(parts) < 4 or parts[-1] != image_name or parts[-2] != 'image_F':
        raise ValueError('missing front-camera source path')
    segment = parts[-3]
    key = recording_key(segment)
    if recording_key(parts[-4]) != key:
        raise ValueError('segment and parent recording disagree')
    w, h = meta['width'], meta['height']
    if not isinstance(w, int) or not isinstance(h, int) or w < 1 or h < 1:
        raise ValueError('invalid image dimensions')
    return {'source_group_id': segment, 'recording_key': key, 'image_size': {'width': w, 'height': h},
            'conditions': {k: data.get(k) for k in ('scenario','road','time','weather','company','sensor')}
            | {'view':'F','source':'aihub_label_metadata'}}


def prepare(images_root, labels_root, existing, train_groups, test_groups, seed=42, dev_groups=0):
    from PIL import Image
    if min(train_groups, test_groups) < 1 or dev_groups < 0:
        raise ValueError('Train/Test must be non-empty, optional Dev >= 0')
    existing = [r for r in existing if r.get('data_kind') == 'real']
    excluded = {recording_key(r['source_group_id']) for r in existing}
    seen_hashes = {r['image_sha256'] for r in existing}
    by_label, by_image = defaultdict(list), defaultdict(list)
    for p in sorted(labels_root.rglob('*.png.json')):
        if not p.name.startswith('._'):
            by_label[p.name[:-5]].append(p)
    for p in sorted(images_root.rglob('*.png')):
        if not p.name.startswith('._'):
            by_image[p.name].append(p)
    stats, groups, rejected = Counter(), defaultdict(list), []
    for name, paths in sorted(by_image.items()):
        stats['image_names'] += 1
        if len(paths) != 1 or len(by_label.get(name, [])) != 1:
            stats['missing_or_ambiguous_pair'] += 1
            rejected.append({'image':name,'reason':'missing_or_ambiguous_pair'})
            continue
        try:
            meta = source_metadata(by_label[name][0], name)
        except (ValueError, KeyError, TypeError, OSError, IndexError) as exc:
            stats['invalid_label_metadata'] += 1
            rejected.append({'image':name,'reason':str(exc)})
            continue
        if meta['recording_key'] in excluded:
            stats['exposed_recording'] += 1
            continue
        groups[meta['recording_key']].append((paths[0], by_label[name][0], meta))
        stats['eligible_metadata_pairs'] += 1
    rng = random.Random(seed)
    group_keys = sorted(groups)
    rng.shuffle(group_keys)
    quotas = {'train':train_groups, 'dev':dev_groups, 'test':test_groups}
    schedule = [s for s,n in quotas.items() for _ in range(n)]
    rng.shuffle(schedule)
    selected, annotation_rows, assignments = [], [], {r['item_id']:'dev' for r in existing}
    for key in group_keys:
        if not schedule:
            break
        candidates = sorted(groups[key], key=lambda r:str(r[0]))
        rng.shuffle(candidates)
        for image, label, meta in candidates:
            try:
                digest = sha(image)
                if digest in seen_hashes:
                    stats['duplicate_image_hash'] += 1
                    continue
                with Image.open(image) as im:
                    if im.size != (meta['image_size']['width'], meta['image_size']['height']):
                        raise ValueError('image dimensions disagree with label')
                    im.verify()
                label_sha = sha(label)
            except (ValueError, OSError) as exc:
                stats['bad_image'] += 1
                rejected.append({'image':image.name,'reason':str(exc)})
                continue
            iid = 'new_'+digest[:24]
            split = schedule.pop()
            seen_hashes.add(digest)
            row = {'item_id':iid,'data_kind':'real','image_file':image.name,
                   'image_relpath':image.relative_to(images_root).as_posix(), 'image_sha256':digest,
                   'source_dataset':'aihub_71784','task':'track1_current_scene','input_type':'single_image',**meta}
            selected.append(row)
            assignments[iid] = split
            annotation_rows.append({'item_id':iid, 'split':split, 'image_relpath':row['image_relpath'],
                 'image_sha256':digest, 'raw_label_relpath':label.relative_to(labels_root).as_posix(),
                 'raw_label_sha256':label_sha, 'annotation_status':'Unreviewed', 'annotator':None,
                 'fields':{k:{'state':None,'object_ids':[],'region_ids':[],'reason':None} for k in FIELDS},
                 'driving_area':None,'objects':[], 'regions':[], 'attributes':None,'actions':None,
                 'note':'독립 검수용 빈 작업지; AI Hub 원본은 GT가 아님. 모델 답안 및 타 검수자 답안 미포함.'})
            break
    if schedule:
        raise ValueError(f'Insufficient valid independent recordings: missing {dict(Counter(schedule))}; no split emitted')
    catalog = existing + selected
    split = {'version':None,'schema_version':VERSION,'assignments':assignments,
             'status':'proposed_not_frozen','seed':seed,'recording_policy':'one new item per parent recording timestamp'}
    if not leak_check(split, {r['item_id']:r for r in catalog})['passed']:
        raise ValueError('backend leak check failed')
    by_recording = defaultdict(set)
    for r in catalog:
        by_recording[recording_key(r['source_group_id'])].add(assignments[r['item_id']])
    if any(len(v)>1 for v in by_recording.values()):
        raise ValueError('parent recording crosses splits')
    report = {'counts':dict(Counter(assignments.values())), 'new_counts':quotas,
              'eligible_recordings':len(groups),'excluded_exposed_recordings':len(excluded),
              'scan':dict(stats),'freeze_ready':False,'additional_checks_needed':['near-duplicate / route overlap review','independent human annotation','class/condition coverage','fully reviewed GT and freeze']}
    return catalog, split, annotation_rows, report, rejected


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--images-root',type=Path,required=True)
    p.add_argument('--labels-root',type=Path,required=True)
    p.add_argument('--existing-items',type=Path,default=Path('backend/store/items.jsonl'))
    p.add_argument('--train-groups',type=int,required=True)
    p.add_argument('--test-groups',type=int,required=True)
    p.add_argument('--dev-groups',type=int,default=0)
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--version',required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_.-]+',a.version) or a.out.exists():
        p.error('valid version and new output directory required')
    catalog, split, rows, report, rejected = prepare(a.images_root,a.labels_root,jsonl(a.existing_items),a.train_groups,a.test_groups,a.seed,a.dev_groups)
    split['version']=a.version
    a.out.mkdir(parents=True,exist_ok=False)
    write_jsonl(a.out/'items_proposed.jsonl',catalog)
    write_json(a.out/'split_proposed.json',split)
    for s in ('train','dev','test'):
        write_jsonl(a.out/f'annotation_requests_{s}.jsonl',[r for r in rows if r['split']==s])
    write_json(a.out/'report.json',report)
    write_jsonl(a.out/'rejected.jsonl',rejected)
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
