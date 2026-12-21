"""Build a separate provisional reference from the private 12-scene PM file."""
import json,hashlib,sys,csv,copy,os
from pathlib import Path
from collections import Counter
from backend.tools.approve_instance_reviews import simple_polygon
from backend.scorer.v11.reference import check_reference
from backend.scorer.v11.instances import valid_box,_entries,score_item
from backend.scorer.score import match_boxes,load_schema,check_format

SHA='c9ae9321726b23c3f751a7bb6422805c7992de3cce4031a1195189708afc13ae'
notes=[
'좌측 SUV와 차고 사이 경계는 보입니다. 오른쪽 화물차 너머에 실제 진입 통로가 있는지 확인해 주세요. 원거리 이륜차 종류도 확인 대상입니다.',
'양쪽 9대는 기존 후보입니다. 중앙선 기준 반대편 차량 및 D 밖 접지만 보이는 차량을 제외할지 확인해 주세요. R2 불확실은 위치 평가에서 제외합니다.',
'오른쪽 사람과 콘 2개 중 벽에 가까운 콘의 밑면이 D 밖으로 보입니다. 왼쪽 주차면 안 차량과 원거리 트럭의 실제 접지도 확인해 주세요.',
'좌측 SUV는 주차선 안으로 보여 제외 제안입니다. 우산 든 두 사람의 발과 D를 대조해 주세요. 전방 T자 접속면을 평가 범위에 넣을지 확인해 주세요.',
'오른쪽 기둥과 차량이 시야를 가리는 경계로 수정했습니다. 그 뒤 실제 통로가 보이면 R2를 재논의하고 통로 근거가 없으면 R3도 재논의해 주세요.',
'원거리 other는 이륜차 가능성이 있습니다. 양쪽 차량 옆의 빈 노면 대신 차체의 차단 경계로 옮겼습니다. 진입로가 실제로 이어지는지 확인해 주세요.',
'두 보행자의 발을 우선 확인해 주세요. 좌측 흰 차는 앞부분이 튀어나와도 바퀴가 주차면 안이면 제외합니다. 오른쪽 벽 앞이 실제 연결부인지 확인해 주세요.',
'중앙 흰 차를 추가했습니다. 오른쪽 주황 표지는 D 밖으로 보여 제외 제안입니다. 왼쪽 사람은 경계 바깥으로 보입니다. 중앙 더 먼 차량은 접지 불명입니다.',
'좌측 흰 차 뒤쪽 차체 경계로 가림 표시를 조정했습니다. 측방 출입이 가능한 곳인지와 우측 경사면의 실제 도로 연결을 확인해 주세요.',
'가까운 오른쪽 사람은 발이 화면 아래에 있어 추가 확정하지 않았습니다. 트럭 옆 사람과 별개입니다. 양쪽 매장 입구가 도로로 이어지는지 확인해 주세요.',
'원거리 오른쪽 앞뒤 인물을 분리했습니다. 왼쪽 작은 대상은 이동수단 가능성이 있어 사람 확정을 보류했습니다. 가까운 오른쪽 두 사람은 발이 노란 선 밖인지 확인해 주세요.',
'양쪽 차체 경계로 가림 단서를 맞췄습니다. 오른쪽 가장 가까운 차량의 접지와 전방 T자 접속면의 포함 범위를 확인해 주세요.'
]
# Coordinates are manual observations on 960 x 540 review renderings.
# Preserve prior judgments separately. Do not promote proposed changes.
changes={
4:[('drop','F_470674','주차선 안으로 보이는 좌측 SUV'),('add','T04','connection',[319,208,514,224])],
5:[('move','reg_occ_lat_1','unknown',[648,160,683,252])],
6:[('move','reg_occ_lat_3','car',[327,195,359,248]),('move','reg_occ_lat_4','car',[565,184,589,268])],
8:[('add','C08','car',[475,273,500,294]),('drop','R1_ai_draft_1','주황 표지 밑면이 D 밖으로 보임')],
9:[('move','reg_occ_lat_2','car',[326,320,358,417])],
11:[('move','obj_new_3','pedestrian',[499,290,506,315]),('add','P11_back','pedestrian',[506,291,511,310]),('drop','obj_new_4','왼쪽 원거리 대상의 종류 및 접지 불명')],
12:[('move','L12_1','car',[239,329,265,373]),('move','L12_2','car',[594,322,617,392]),('add','T12','connection',[390,305,558,320])]}
# Additional visual checks. These are not counted as positive targets.
look={1:[(341,159,380,194)],2:[(428,161,498,194)],3:[(758,286,798,336)],5:[(596,186,653,238)],6:[(442,140,469,177)],7:[(0,182,306,339)],8:[(506,264,525,278)],10:[(765,301,895,540)],11:[(753,296,841,539)],12:[(772,307,960,471)]}
def dump(x):return json.dumps(x,ensure_ascii=False)
def save(p,rows):
    with p.open('x',encoding='utf8') as f:
        for r in rows:print(dump(r),file=f)
def rect(coords):
    x,y,u,v=[round(a/b,7) for a,b in zip(coords,[960,540]*2)]
    return [x,y,u,v],[[x,y],[u,y],[u,v],[x,v]]
def intersects(poly,box):
    pts=list(poly)
    for k,t,s in [(0,box[0],1),(1,box[1],1),(0,box[2],-1),(1,box[3],-1)]:
        out=[]
        for a,b in zip(pts,pts[1:]+pts[:1]):
            inside=lambda v:s*(v[k]-t)>=0
            if inside(a)!=inside(b):
                u=(t-a[k])/(b[k]-a[k])
                out.append([x+u*(y-x) for x,y in zip(a,b)])
            if inside(b):out.append(b)
        pts=out
    return bool(pts)

def build(src,out):
    if hashlib.sha256(src.read_bytes()).hexdigest()!=SHA:raise ValueError('Unexpected private source version')
    rows=[json.loads(l) for l in src.read_text().splitlines()]
    cat={x['item_id']:x for x in rows}
    if len(cat)!=12:raise ValueError('coverage')
    out.mkdir(parents=True,exist_ok=False)
    raw=[];ed=[];dec=[];table=[];audit=[]
    for n,z in enumerate(rows,1):
        r=z['reference'];iid=z['item_id'];e=z['editor'];old=copy.deepcopy(e['instances']);removed=[];changed=[]
        if r['item_id']!=iid:raise ValueError(iid)
        for op,key,kind,*pos in changes.get(n,[]):
            if op=='drop':
                v=next(o for o in e['instances'] if o['id']==key)
                removed.append(dict(before=v,reason=kind));e['instances'].remove(v)
                r['objects']=[o for o in r['objects'] if o['object_id']!=key];continue
            box,poly=rect(pos[0]);changed.append(key)
            if op=='move':
                v=next(o for o in e['instances'] if o['id']==key)
                v.update(polygon=poly,anchor=None,**{'class':kind})
                obj=next(o for o in r['objects']+r['regions'] if o.get('object_id',o.get('region_id'))==key)
                if 'region_id' in obj:obj.update(occluder_class=kind)
            else:
                region=kind=='connection'
                e['instances'].append(dict(id=key,field='R2' if region else 'R1',polygon=poly,anchor=None,**{'class':'unknown' if region else kind}))
                if region:
                    obj=dict(region_id=key,type='connection',occluder_class=None);r['regions'].append(obj)
                else:
                    obj=dict(object_id=key,semantic_role='actor',placement='unknown',truncated='U',location='in_D',orientation='unknown',**{'class':kind});r['objects'].append(obj)
            obj.update(bbox_xyxy_norm=box,polygon_xy_norm=poly,polygon_reviewed=False,proximity_anchor_y=None)
        r.update(annotation_status='Draft',reference_version='box12-proposal-v2',reviewed_fields=[],instance_reviewed_fields=[],objects_reviewed=False,actions_reviewed=False)
        for o in r['regions']:o['geometry_status']='visible_boundary_proposal'
        for rel,obs in list(r['relations'].items())+list(r['context'].items()):
            if rel not in ['R1','R2','R3','lateral_occlusion']:continue
            ids=[o['object_id'] for o in r['objects']] if rel=='R1' else [o['region_id'] for o in r['regions'] if (o['type']=='connection')==(rel=='R2')]
            obs['object_ids' if rel=='R1' else 'region_ids']=ids
            obs['reason']='기존 상태 유지. '+rel+' 후보 '+str(len(ids))+'개. '+notes[n-1]
            if rel in e['states']:e['states'][rel]['reason']=obs['reason']
        z.update(stage='consensus_proposal',annotator='AI-assisted Box proposal v2',provenance=dict(parent_sha256=SHA,human_consensus_pending=True,note=notes[n-1]))
        errors=check_reference(r,cat)
        if errors or not simple_polygon(r['driving_area']):raise ValueError((n,errors))
        seen=set()
        for rel in ['R1','R2','R3']:
            ents,unknown=_entries(r,rel)
            if unknown or bool(ents)!=(r['relations'][rel]['state']=='P'):raise ValueError((n,rel))
            for o in ents:
                k=o.get('object_id',o.get('region_id'));box=o['bbox_xyxy_norm']
                if not valid_box(box) or not simple_polygon(o['polygon_xy_norm']) or k in seen:raise ValueError(k)
                seen.add(k)
                zone="n/a"
                if rel=="R1":
                    x,y,u,v=box
                    zone="inspect_D" if not intersects(r["driving_area"],[x,y+.75*(v-y),u,v]) else "contact_unverified"
                table.append([n,iid,rel,k,o.get('class',o.get('type')),o.get('occluder_class'),*box,zone,'revised' if k in changed else 'inherited','Draft'])
        if seen!={o['id'] for o in e['instances']}:raise ValueError(n)
        audit.append(dict(scene=n,item_id=iid,old=old,removed=removed,changed=changed,inspect_only_960x540=look.get(n,[]),note=notes[n-1]))
        ed.append(z);raw.append(r);dec.append(dict(item_id=iid,all_definite_instances_checked=False,all_polygons_reviewed=False,polygon_reviewed_ids=[],note=''))
    for nm,x in [('references_draft',raw),('consensus_candidate',ed),('decisions_blank',dec),('audit',audit)]:save(out/(nm+'.jsonl'),x)
    with (out/'boxes.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow('scene item_id relation id kind occluder x1 y1 x2 y2 contact_check source status'.split());w.writerows(table)
    print('Validated drafts',len(raw),Counter(x[2] for x in table))
    return raw

def diagnostic(raw,root,out):
    # Same format checker and matching function as the backend, no approval override.
    result=[];summary={}
    for model in 'ab':
        ct=Counter()
        for ref in raw:
            iid=ref['item_id'];p=json.loads((root/('kakao_diag_'+model)/'predictions'/(iid+'.json')).read_text())
            if p.get('item_id')!=iid:raise ValueError('prediction ID mismatch')
            if any(x['status']!='excluded' for x in score_item(iid,p,ref)['relations'].values()):raise ValueError('draft entered official scoring')
            fmt=check_format(iid,p,load_schema('1.1-review'))
            ct['valid']+=int(fmt['valid'])
            pred=fmt['parsed']['track1'] if fmt['valid'] else {}
            for rel in ('R1','R2','R3'):
                if ref['relations'][rel]['state']=='U':continue
                gt,_=_entries(ref,rel);pp,unknown=_entries(pred,rel)
                measurable=[o for o in pp if valid_box(o.get('bbox_xyxy_norm'))]
                m=match_boxes(measurable,gt,.5,kind_key='class' if rel=='R1' else 'type')
                ct[rel+'_matched']+=len(m['pairs']);ct[rel+'_candidate']+=len(gt)
                ct[rel+'_unmatched_prediction']+=len(pp)-len(m['pairs'])+len(unknown)
                if not fmt['valid']:ct[rel+'_lost_to_format']+=len(gt)
                result.append(dict(scope='draft_diagnostic_only',model=model,item_id=iid,relation=rel,valid=fmt['valid'],missing_ids=unknown,unmeasurable=len(pp)-len(measurable),**m))
        summary[model]=dict(ct)
    save(out/'diagnostic_only.jsonl',result)
    (out/'diagnostic_summary.json').write_text(dump(summary))
    print(summary)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path);p.add_argument('output',type=Path);p.add_argument('--model-root',type=Path)
    a=p.parse_args();os.umask(0o077)
    refs=build(a.source,a.output)
    if a.model_root:diagnostic(refs,a.model_root,a.output)
