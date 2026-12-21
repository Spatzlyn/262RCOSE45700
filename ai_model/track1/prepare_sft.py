"""Export fully approved Track 1 Train references into a private SFT manifest."""
import argparse
import hashlib
import json
from pathlib import Path

from backend.scorer.quality import leak_check
from backend.scorer.v11.contract import VERSION, FIELDS, CORE, SCHEMA, validate
from backend.scorer.v11.reference import check_reference
from backend.scorer.v11.policy import check_actions
from backend.tools.prepare_independent_track1 import jsonl, recording_key, sha, write_json

ROOT = Path(__file__).resolve().parents[2]
PROMPTS = ROOT/'backend/worker/prompts'
MODEL_ID = 'google/gemma-4-E4B-it'
REVISION = '4ecc2ba63bcac23ba4a767fc87025b1450f84c9c'
ATTRS = {'traffic_direction','direction_match','sidewalk_left','sidewalk_right'}


def get_prompt(version):
    if version not in ('prompt_v11_a','prompt_v11_b'):
        raise ValueError('Use a versioned v1.1 prompt')
    d=PROMPTS/version
    meta=json.loads((d/'prompt.json').read_text(encoding='utf-8'))
    system=(d/'system.txt').read_bytes().replace(b'\r\n',b'\n')
    task=(d/'task.txt').read_bytes().replace(b'\r\n',b'\n')
    for b,key in ((system,'system_sha256'),(task,'task_sha256')):
        if hashlib.sha256(b).hexdigest()!=meta[key]:
            raise ValueError('Prompt content mismatch')
    return meta, system.decode(), task.decode()


def target_from_ref(r, items):
    iid=r['item_id']
    errors=check_reference(r,items)
    if errors:
        raise ValueError(f'{iid}: reference invalid: {errors}')
    if (r['annotation_status']!='Reviewed' or not set(FIELDS).issubset(r.get('reviewed_fields',[]))
            or not r.get('objects_reviewed') or not r.get('actions_reviewed')
            or not ATTRS.issubset(r.get('attributes_reviewed_fields',[]))
            or any(r['relations'][k]['state'] in ('P','U') and k not in r.get('evidence_reviewed_fields',[]) for k in CORE)):
        raise ValueError(f'{iid}: partial/unreviewed reference cannot supervise a full output')
    # No fabricated object roles, placement, action targets or unknown reasons.
    # Reviewers must provide contract-complete objects, regions and actions.
    ts=SCHEMA['properties']['track1']['properties']
    def project(obj, fields):
        return {k:obj[k] for k in fields}
    def project_rows(rows, key):
        return [project(x,ts[key]['items']['required']) for x in rows]
    obs={**r['relations'],**r['context']}
    try:
        track={'attributes':project(r['attributes'],ts['attributes']['required']),
               'objects':project_rows(r['objects'],'objects'),
               'regions':project_rows(r['regions'],'regions'),
               'relations':r['relations'],'context':r['context'],
               'actions':project_rows(r['actions'],'actions'),
               'unknowns':list(dict.fromkeys(obs[k]['reason'] for k in FIELDS if obs[k]['state']=='U'))}
    except (KeyError, TypeError) as exc:
        raise ValueError(f'{iid}: missing approved target field {exc}') from exc
    result={'item_id':iid,'schema_version':VERSION,'track1':track,
            'track2':{'status':'missing_input','target_object_id':None},
            'track3':{'status':'missing_input','speed_change':None,'direction_change':None}}
    validation=validate(result,iid)
    if validation:
        raise ValueError(f'{iid}: target violates prediction contract: {validation}')
    action=check_actions(result,r,True)
    if action.get('status')!='computed' or action.get('value') is not True:
        raise ValueError(f'{iid}: action policy not accepted: {action}')
    return result


def resolve_image(root, rel):
    path=(root/rel).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError(f'Image missing or outside image root: {rel}')
    return path


def prepare(items, refs, split, root, prompt_version):
    if split.get('schema_version')!=VERSION or not split.get('version') or not leak_check(split,items)['passed']:
        raise ValueError('Invalid split or source group leak')
    if split.get('status') not in ('approved','frozen'):
        raise ValueError('Split must be approved by PM/data reviewer before training')
    assigned=split['assignments']
    if set(assigned.values())-{'train','dev','test'} or 'test' not in assigned.values():
        raise ValueError('Independent Test allocation is required even though Test is never exported')
    group_splits={}
    hashes={}
    for iid,part in assigned.items():
        x=items[iid]
        if x.get('data_kind')!='real':
            raise ValueError(f'{iid}: only real catalog items may be assigned')
        if iid.startswith(('pilot_','candidate_')) and part!='dev':
            raise ValueError(f'{iid}: exposed Pilot/candidates must stay Dev')
        key=recording_key(x['source_group_id'])
        if key in group_splits and group_splits[key]!=part:
            raise ValueError('Parent recordings cross splits')
        group_splits[key]=part
        digest=x['image_sha256']
        if digest in hashes and hashes[digest]!=part:
            raise ValueError('Image hash crosses splits')
        hashes[digest]=part
    train=sorted(i for i,s in assigned.items() if s=='train')
    if not train:
        raise ValueError('No Train rows; no training artifact emitted')
    meta,_,_=get_prompt(prompt_version)
    rows=[]
    for iid in train:
        x=items[iid]
        if iid not in refs:
            raise ValueError(f'{iid}: missing reviewed reference')
        target=target_from_ref(refs[iid],items)
        path=resolve_image(root,x['image_relpath'])
        if sha(path)!=x['image_sha256']:
            raise ValueError(f'{iid}: image hash mismatch')
        rows.append({'item_id':iid,'split':'train','source_group_id':x['source_group_id'],
                     'image_relpath':x['image_relpath'],'image_sha256':x['image_sha256'],
                     'reference_version':refs[iid]['reference_version'],
                     'reference_sha256':hashlib.sha256(json.dumps(refs[iid],sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
                     'assistant_target':target})
    return {'schema_version':VERSION,'split_version':split['version'],'split_sha256':hashlib.sha256(json.dumps(split,sort_keys=True).encode()).hexdigest(),
            'prompt':{k:meta[k] for k in ('version','system_sha256','task_sha256')},
            'model_id':MODEL_ID,'revision':REVISION,'rows':rows,'n_train':len(rows),'test_rows_exported':0}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('items','references','split','images-root','out'):
        p.add_argument('--'+arg,type=Path,required=True)
    p.add_argument('--prompt',default='prompt_v11_a')
    a=p.parse_args()
    if a.out.exists(): p.error('Refusing to overwrite existing training manifest')
    manifest=prepare({r['item_id']:r for r in jsonl(a.items)},{r['item_id']:r for r in jsonl(a.references)},
                     json.loads(a.split.read_text(encoding='utf-8')),a.images_root,a.prompt)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    write_json(a.out,manifest)
    print(json.dumps({'n_train':manifest['n_train'],'test_rows_exported':0,'manifest_sha256':sha(a.out)}))


if __name__=='__main__':
    main()
