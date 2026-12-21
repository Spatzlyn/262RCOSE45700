"""CPU-only executable contract tests; synthetic images are not evaluation data."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from backend.scorer.v11.contract import VERSION, FIELDS, CORE
from backend.tools.prepare_independent_track1 import prepare, recording_key, sha
from ai_model.track1.prepare_sft import prepare as prepare_sft, target_from_ref
from ai_model.track1.train_qlora import assistant_mask, check_manifest, messages_for


def tiny_image(root, name, color):
    p=root/name
    Image.new('RGB',(8,8),color).save(p)
    return p


def all_absent(iid,digest):
    o=lambda s:{'state':s,'object_ids':[],'region_ids':[],'reason':'-'}
    return {'item_id':iid,'schema_version':VERSION,'reference_version':'synthetic-test',
            'image_sha256':digest,'annotation_status':'Reviewed','reviewers':['fixture'],
            'reviewed_fields':list(FIELDS),'objects_reviewed':True,'actions_reviewed':True,
            'attributes_reviewed_fields':['traffic_direction','direction_match','sidewalk_left','sidewalk_right'],
            'evidence_reviewed_fields':[], 'driving_area':[[0,1],[.5,.5],[1,1]],
            'objects':[],'regions':[], 'relations':{k:o('A') for k in CORE},
            'context':{k:o('NA' if k=='connection_actor' else 'A') for k in FIELDS if k not in CORE},
            'attributes':{'traffic_direction':'Unknown','direction_match':'Unknown','sidewalk_left':'A','sidewalk_right':'A'},
            'actions':[{'code':'MONITOR_AHEAD','condition':'no_condition','based_on':[ *CORE,'bottleneck'],'reason':'현재 관계 없음'}]}


class TestIndependentTraining(unittest.TestCase):
    def test_split_excludes_segments_duplicates_and_is_deterministic(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); images=root/'images'; labels=root/'labels'; images.mkdir(); labels.mkdir()
            for i,group in enumerate(['230918_142319_K(1)','230918_142319_V(2)','230918_142320_K(1)','230918_142321_V(2)','230918_142322_V(1)']):
                name=f'{i}_F.png'; tiny_image(images,name,(i,10,30))
                parent=group.split('(')[0]
                (labels/(name+'.json')).write_text(json.dumps({'png_filename':name,'images':[{'file_name':f'base/{parent}/{group}/image_F/{name}','width':8,'height':8}]}))
            existing=[{'item_id':'pilot_001','data_kind':'real','source_group_id':'230918_142319_K(3)','image_sha256':'0'*64}]
            c,s,r,report,_=prepare(images,labels,existing,1,1)
            self.assertEqual(report['scan']['exposed_recording'],2)
            self.assertEqual(report['counts'],{'dev':1,'train':1,'test':1})
            self.assertEqual((c,s,r),prepare(images,labels,existing,1,1)[:3])
            self.assertTrue(all(row['annotation_status']=='Unreviewed' and row['driving_area'] is None for row in r))
            self.assertEqual(len({recording_key(x['source_group_id']) for x in c}),3)
            _,_,_,test_only,_=prepare(images,labels,existing,0,2)
            self.assertEqual(test_only["new_counts"],{"train":0,"dev":0,"test":2})
            with self.assertRaisesRegex(ValueError,'Insufficient'):
                prepare(images,labels,existing,3,3)

    def test_sft_only_approved_train_and_mask(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            train=tiny_image(root,'train.png',(1,2,3)); test=tiny_image(root,'test.png',(1,2,4))
            items={iid:{'item_id':iid,'data_kind':'real','image_sha256':sha(image),'image_relpath':image.name,'source_group_id':group}
                   for iid,image,group in [('new_train',train,'230918_142320_K(1)'),('new_test',test,'230918_142321_V(1)')]}
            ref=all_absent('new_train',sha(train)); refs={'new_train':ref}
            split={'version':'fixture','schema_version':VERSION,'status':'approved','assignments':{'new_train':'train','new_test':'test'}}
            m=prepare_sft(items,refs,split,root,'prompt_v11_a')
            self.assertEqual([x['item_id'] for x in m['rows']],['new_train'])
            self.assertEqual(m['test_rows_exported'],0)
            path=root/'train.json'; path.write_text(json.dumps(m))
            self.assertEqual(check_manifest(path,root)['n_train'],1)
            msgs=messages_for(m['rows'][0],train,'prompt_v11_a')
            self.assertEqual([x['role'] for x in msgs],['system','user'])
            self.assertNotIn('assistant_target',str(msgs))
            self.assertEqual(assistant_mask([10,20],[10,20,30,40]),[-100,-100,30,40])
            with self.assertRaises(ValueError): assistant_mask([10,20],[10,99,30])
            partial=copy.deepcopy(ref); partial['objects_reviewed']=False
            with self.assertRaisesRegex(ValueError,'partial/unreviewed'): target_from_ref(partial,items)
            cross=copy.deepcopy(items); cross['new_test']['source_group_id']='230918_142320_V(2)'
            with self.assertRaisesRegex(ValueError,'Parent recordings'): prepare_sft(cross,refs,split,root,'prompt_v11_a')
            wrong=copy.deepcopy(m); wrong['rows'][0]['split']='test'; path.write_text(json.dumps(wrong))
            with self.assertRaisesRegex(ValueError,'Invalid Train'): check_manifest(path,root)


if __name__=='__main__':
    unittest.main()
