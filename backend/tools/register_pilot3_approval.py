"""Register the PM's adoption of the data-part pilot3 state labels, not geometry."""
import argparse
import hashlib
import json
from pathlib import Path

from backend.app import store
from backend.scorer.v11.contract import VERSION, FIELDS
from backend.tools.import_references import import_references, import_split

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'data_handoff/pilot3/pilot3_annotations.jsonl'
SOURCE_SHA = '85fa40f878bc4736f6cf28b5c88874eff5ef71a1dede7b07e47b7e7d65d76129'
REVISION = '1.1-pilot3-reviewed-20261203'
EXPECTED = {
    'candidate_01009110': ('P','P','P','U','A','P','A'),
    'candidate_01036668': ('P','P','P','P','P','P','A'),
    'candidate_01001486': ('P','U','P','U','A','P','P'),
}


def make_refs():
    raw = SOURCE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCE_SHA:
        raise ValueError('Unexpected source; PM approval is limited to the cited handoff revision')
    items = store.items()
    by_hash = {r['image_sha256']: i for i, r in items.items() if i in EXPECTED}
    refs = []
    for line in raw.decode().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        iid = by_hash[r['image_sha256']]
        if tuple(({**r['relations'], **r['context']})[k]['state'] for k in FIELDS) != EXPECTED[iid]:
            raise ValueError('Unexpected approved state labels')
        r.pop('draft_kind', None)
        r.pop('annotator_kind', None)
        r.update(item_id=iid, annotation_status='Reviewed', reference_version=REVISION,
                 reviewed_fields=list(FIELDS), reviewers=['한태문', '윤유경'],
                 objects_reviewed=False, actions_reviewed=False, evidence_reviewed_fields=[],
                 attributes_reviewed_fields=[],
                 review_provenance={'kind': 'PM_adoption_of_data_reviewer_states',
                                    'source': 'data_handoff/pilot3/pilot3_annotations.jsonl',
                                    'source_sha256': SOURCE_SHA,
                                    'registration_date': '2026-12-03',
                                    'note': 'PM accepted data-part judgments in chat; no new independent human round, geometry, evidence, attributes or action approval claimed.'})
        refs.append(r)
    if {r['item_id'] for r in refs} != set(EXPECTED):
        raise ValueError('Unexpected set of approved items')
    for r in refs:
        current = store.references(VERSION).get(r['item_id'])
        if current and current != r:
            raise ValueError('Refusing to replace a different current reference: '+r['item_id'])
    return refs


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--apply', action='store_true', help='Apply to configured BACKEND_STORE; default validates only')
    args = p.parse_args()
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        ref = Path(d) / 'refs.jsonl'
        ref.write_text(''.join(json.dumps(x, ensure_ascii=False)+'\n' for x in make_refs()), encoding='utf-8')
        split = {'version': 'v11-pilot-dev-20261203', 'schema_version': VERSION,
                 'assignments': {i: 'dev' for i, r in store.items().items() if r.get('data_kind')=='real'},
                 'note': 'All exposed Pilot and candidate scenes are Dev; never independent Train/Test.'}
        sp = Path(d) / 'split.json'
        sp.write_text(json.dumps(split), encoding='utf-8')
        for fn, path in [(import_references, ref), (import_split, sp)]:
            result = fn(path, True)
            print(json.dumps(result, ensure_ascii=False))
            if not result['ok']:
                return 1
        if args.apply:
            for fn, path in [(import_references, ref), (import_split, sp)]:
                result = fn(path, False)
                print(json.dumps(result, ensure_ascii=False))
                if not result['ok']:
                    return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
