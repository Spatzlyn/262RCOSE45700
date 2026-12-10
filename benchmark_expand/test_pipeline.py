"""Synthetic end-to-end smoke test, no GPU or dataset required."""
import tempfile
from .build import *
from . import review,finalize,source_score,evaluate

def test_pipeline():
    with tempfile.TemporaryDirectory() as t:fixture(Path(t))

def fixture(root):
    for d in ['images/K','labels/K','final_1210']:(root/d).mkdir(parents=True)
    items=[]
    for j in range(424):
        name=f'CK_{j}_F.png';path=root/'images/K'/name
        Image.new('RGB',(80,48),(j%256,j//256,50)).save(path)
        g=f'230901_{j:06d}_K'
        write(root/'labels/K'/(name+'.json'),dict(png_filename=name,images=[dict(id=j,width=80,height=48,file_name=f'd/{g}/{g}(1)/image_F/{name}')],
            category=[dict(id=98,name='Adult')],annotations=[dict(id=1,image_id=j,category_id=98,bbox=[1,2,5,6],segmentation={})]))
        items.append(dict(item_id=str(j),image_relpath='K/'+name,image_sha256=sha(path),source_group_id=g,data_kind='real'))
    lines(root/'old',items[:12]);write(root/'final_1210/diagnostic_input.json',dict(items=items[12:24]))
    b=root/'out';build(root,b,root/'old')
    assert read(b/'stats.json')['source']['images']==400
    assert read(b/'stats.json')['core']['recordings']==30
    assert not set(read(b/'stats.json')['excluded_recordings'])&{r['recording'] for r in rows(b/'selected.jsonl')}
    answers={i['item_id']:dict(id=i['item_id'],sha=i['image_sha256'],R1='P',R2='A',R3='U',qc='',note='example',decision='keep') for i in read(b/'core_input.json')['items']}
    write(b/'draft',dict(stage='AI_draft',answers=answers));finalize.prepare(b,'core',b/'draft')
    write(b/'approved',dict(stage='resolution',reviewer='fixture',answers=answers,round=sha(b/'draft')))
    finalize.seal(b,'core',b/'draft',b/'approved')
    sealed=next(b.glob('core_final_*/sealed'))
    for k in 'ab':
        d=sealed/'runs'/k;d.mkdir(parents=True)
        write(d/'meta.json',dict(lock=sha(sealed/'lock.json'),prompt='test',settings={},protocol='fixture'))
        for arm in ('compact','zoom'):
            (d/arm).mkdir()
            for i,v in answers.items():
                write(d/arm/(i+'.json'),dict(item_id=i,input_sha256=v['sha'],status='ok',output_text='{"R1":"A","R2":"A","R3":"U","objects":[]}'))
    evaluate.score(sealed)
    assert read(sealed/'scores.json')['runs']['a_compact']['state_correct']==60
    for k in 'ab':write(b/k,dict(stage='review',reviewer=k,answers=answers))
    review.compare(b,'core',b/'a',b/'b')
    review.seal(next(b.glob('core_review_*')),'fixture','joint',None)
    lines(b/'predictions',[dict(item_id=i,objects=[dict(category='pedestrian',box=[1/80,2/48,6/80,8/48])]) for i in answers])
    assert source_score.score(b,b/'predictions')['by_category']['pedestrian']['tp']==30
    assert zipfile.ZipFile(b/'ReviewPack.zip').testzip() is None
    print('PIPELINE_OK')

if __name__=='__main__':test_pipeline()
