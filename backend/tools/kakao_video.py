"""Private paired selection diagnostic. No writes to official scores."""
import argparse
from collections import Counter
import json
from pathlib import Path


def read(p):
    return json.loads(p.read_text(encoding='utf-8'))


def answer(d, ids):
    try:
        v = read(d/'select_raw.txt')
        if list(v)==['target_id'] and type(v['target_id']) is int and v['target_id'] in ids:
            return v['target_id']
    except (OSError,ValueError,TypeError):
        pass
    return None


def main():
    p=argparse.ArgumentParser()
    for key in ['refs','single','history']:
        p.add_argument(key,type=Path)
    p.add_argument('--early-draft',action='store_true',help='Separate exploratory 2–4 s source-label diagnostic only')
    a=p.parse_args()
    x,y=[read(d/'run_meta.json') for d in (a.single,a.history)]
    if any(x[k]!=y[k] for k in ('model','generation','seed','requested_item_ids','candidate_manifest_sha256')):
        raise ValueError('Unmatched runs')
    prefix='paired-v1-early-' if a.early_draft else 'paired-v1-'
    if [m['prompt_version'] for m in (x,y)]!=[prefix+'single',prefix+'history']:
        raise ValueError('Wrong protocols')
    if any(m['response_policy']!='first_response' for m in (x,y)):
        raise ValueError('Need actual inference')
    refs={}
    for line in a.refs.read_text().splitlines():
        r=json.loads(line)
        if r['item_id'] in refs:
            raise ValueError('Duplicate reference')
        refs[r['item_id']]=r
    ids=x['requested_item_ids']
    if not ids or set(ids)!=set(refs) or len(ids)!=len(refs):
        raise ValueError('Use only the matched reviewed set')
    rows=[]
    for i in ids:
        r=refs[i]
        if (r['annotation_status']!=('Draft' if a.early_draft else 'Reviewed') or r['event_time_status']!='Reviewed' or (not a.early_draft and not r['target_visible'])):
            raise ValueError(i)
        dirs=[a.single/i,a.history/i]
        u,v=[read(d/'input_record.json') for d in dirs]
        if (any(u[k]!=v[k] for k in ('item_id','video_sha256','decoded_last_frame_index','plain_rgb_sha256',
                                     'marked_rgb_sha256','candidate_ids','prompt_sha256')) or
            u['item_id']!=i or u['frame_indices']!=v['frame_indices'][-1:] or len(v['frame_indices'])<2):
            raise ValueError('Unmatched inputs '+i)
        candidates=u['candidate_ids']
        gt=r['target_candidate_ids']
        if not gt or not set(gt)<=set(candidates):
            raise ValueError(i)
        s,h=[answer(d,candidates) for d in dirs]
        rows.append(dict(item=i,multi=len(candidates)>1,single=s,history=h,
                         change=('hit' if s in gt else 'miss')+'_'+('hit' if h in gt else 'miss')))
    def summary(group):
        c=Counter(z['change'] for z in group)
        return dict(n=len(group),single_hits=c['hit_hit']+c['hit_miss'],history_hits=c['hit_hit']+c['miss_hit'],
                    gained=c['miss_hit'],lost=c['hit_miss'],invalid={k:sum(z[k] is None for z in group) for k in ('single','history')})
    print(json.dumps(dict(scope="exploratory_unverified_2_to_4s" if a.early_draft else "reviewed_2s",all=summary(rows),multi=summary([z for z in rows if z['multi']]),items=rows),indent=2))


if __name__=='__main__':
    main()
