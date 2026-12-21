import json
from PIL import Image
from ai_model.track1.followup import views,interpret,assess,summarize


def test_fixed():
    image=Image.new('RGB',(100,50))
    assert views(image,False)[1]==[(0,0,100,50)]
    assert views(image,True)[1][1:]==[(0,0,60,30),(40,0,100,30),(0,20,60,50),(40,20,100,50)]


def record():
    return dict(item_id='x',input_sha256='hash',status='ok',output_text=json.dumps(dict(
        R1='P',R2='A',R3='U',objects=[dict(box=[.1,.2,.15,.3],**{'class':'pedestrian'})])))


def test_fence():
    p=record()
    assert interpret('x',p,False)[0]
    p['output_text']='```json\n'+p['output_text']+'\n```'
    ok,states,pred,_=interpret('x',p,False)
    assert not ok and len(states)==3 and len(pred)==1


def test_malformed():
    for text in ('', 'null','[]','{"R1":"P"}', '{"R1":"P","R2":"A","R3":"U","objects":[{"class":"car","box":[1,1,0,0]}]}'):
        assert not interpret('x',dict(record(),output_text=text),False)[0]


def test_no_double_credit():
    ref=dict(item_id='x',image_sha256='hash',relations=dict(R1=dict(state='P',object_ids=['p','q']),
        R2=dict(state='A'),R3=dict(state='P')),objects=[dict(object_id=i,bbox_xyxy_norm=[.1,.2,.15,.3],
        **{'class':'pedestrian'}) for i in ('p','q')])
    rows=[assess(ref,record(),False),assess(ref,dict(record(),status='timeout'),False)]
    s=summarize(rows)
    assert s['small']=='1/4' and s['관계값 정답']=='2/6' and s['각 규격 통과']=='1/2'
