import unittest,json,tempfile
from pathlib import Path
from unittest.mock import patch
import dsik_t2_audit as audit
import dsik_track2 as d

def fenced(obj):
    return chr(96)*3+'json\n'+json.dumps(obj)+'\n'+chr(96)*3

class TestFormat(unittest.TestCase):
    t=dict(candidate_ids=[2,3],width=1000,height=500)
    def test_unambiguous(self):
        self.assertEqual(audit.parse(fenced({'target_id':3}),'select',self.t),(3,'fence'))
        for obj in [{'selected_pedestrian':{'box_2d':[450,150,680,320]}},{'selected_person':6,'box_2d':[450,150,680,320]}]:
            self.assertEqual(audit.parse(fenced(obj),'box',self.t),([150,225,320,340],'wrapper'))
        self.assertEqual(audit.parse('{"target_id":2}','select',self.t),(2,'original'))
    def test_not_repaired(self):
        for z in [True,2.1,0,1,4,'3',None]:
            self.assertIsNone(audit.parse(fenced({'target_id':z}),'select',self.t)[0])
        for z in ['explanation '+fenced({'target_id':3}),'{"target_id":2,"target_id":3}',fenced({'selected_person':2})]:
            self.assertIsNone(audit.parse(z,'select',self.t)[0])
        for z in [{'box_2d':[0,5,5,3]}, {'box_2d':[1,2,3,1001]},
                  {'selected_person':{'box_2d':[1,2,3,4]},'box_2d':[1,3,5,7]},
                  [{'box_2d':[1,2,3,4]}]*2,{'wrong_box':[1,2,3,4]}]:
            self.assertIsNone(audit.parse(fenced(z),'box',self.t)[0])
    def test_separate_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);src=base/'paired';box=[150,225,320,340]
            t=dict(self.t,decision_frame_index=1,item_id='x',clip_id='c',decision_time_s=1,
                   candidates=[dict(candidate_id=2,bbox_xyxy_px=[10,20,40,80]),dict(candidate_id=3,bbox_xyxy_px=box)])
            r=dict(target_candidate_ids=[3],target_box_xyxy_px=box,event_time_s=2)
            rows=[('dev',base,t,r,'X')]
            prev=[]
            for m in d.MODELS:
                for arm in d.ARMS:
                    prev.append(dict(split='dev',model=m,arm=arm,n=1,subset='all',select=0,loc50=0,joint=0))
                    for task in ('select','box'):
                        obj={'target_id':3} if task=='select' else {'selected_person':6,'box_2d':[450,150,680,320]}
                        d.save(src/m/'x'/arm/(task+'.json'),dict(meta=dict(indices=[1],item='x',model=m,task=task,sha256='X'),raw=fenced(obj)))
            d.save(src/'summary.json',dict(times=1,task_responses=16,summary=prev))
            before=d.sha(src/'summary.json')
            with patch.object(d,'BASE',base),patch.object(d,'records',return_value=rows):
                audit.main();audit.main()
            self.assertEqual(d.sha(src/'summary.json'),before)
            self.assertTrue(all(r['joint']==1 and r['old_joint']==0 for r in d.read(base/'format_audit_v1/audit.json')['summary']))
if __name__=='__main__':unittest.main()