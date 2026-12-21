import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
from test_dsik_track2 import make_video
import dsik_t2_source as s
import dsik_track2 as d

class TestSource(unittest.TestCase):
    def test_assignment(self):
        for z in ['true',True,1]:self.assertTrue(s.flag(z))
        for z in ['false',False,0,None]:self.assertFalse(s.flag(z))
        with self.assertRaises(ValueError):s.flag('ambiguous')
    def test_single_and_multiple(self):
        with tempfile.TemporaryDirectory() as td,ExitStack() as stack:
            root=Path(td);src=root/'intake';cache=src/'cache';out=root/'out';out.mkdir()
            stack.enter_context(patch.object(s,'OUT',out))
            stack.enter_context(patch.object(s,'IN',src))
            stack.enter_context(patch.object(d,'CK',{m:root for m in d.MODELS}))
            stack.enter_context(patch.object(d,'gpu_free'))
            d.save(root/'config.json',{})
            stem='bb_1_123456_pedestrian_121_123';folder=cache/stem;folder.mkdir(parents=True)
            fp=cache/(stem+'.mp4');make_video(fp)
            one=dict(category='pedestrian',bbox=[40,24,80,48],isObjectA=True)
            two=dict(category='pedestrian',bbox=[0,0,10,80],isObjectA=False)
            boxes={}
            for k,people in [(1,[one]),(2,[one,dict(two,isObjectA=True)]),(20,[one,two]),(32,[one,two])]:
                d.save(folder/(str(k)+'.json'),dict(sequence_frame_number=k,objects=people))
                boxes[str(k)]=sorted([[x,y,x+w,y+h] for x,y,w,h in [o['bbox'] for o in people]])
            a=dict(path=str(fp),times=[k/15 for k in range(60)],clip=stem,boxes=boxes,size=[160,96],sha=d.sha(fp),similar=[])
            d.save(src/'inventory.json',{'items':[a]})
            self.assertEqual(s.marked(a,cache),{'1':1,'20':2,'32':2})
            rows=s.prepare();s.prepare()
            self.assertEqual(len(rows),1);self.assertEqual(rows[0]['decision_frame_index'],19)
            self.assertTrue(all(k not in (out/'inputs.json').read_text() for k in ['isObjectA','target','event_time','flagged']))
            seen=[]
            def infer(images,q):
                seen.append(q);self.assertEqual(len(images),1)
                val='{"selected_pedestrian":{"box_2d":[250,250,750,750]}}' if q==d.BOX else '{"target_id":2}'
                return chr(96)*3+'json\n'+val+'\n'+chr(96)*3
            stack.enter_context(patch.object(d,'engine',return_value=infer))
            for m in d.MODELS:
                s.worker(m);s.worker(m)
            self.assertEqual(len(seen),4)
            s.score()
            stat=d.read(out/'summary.json')
            self.assertTrue(all(r['joint']==1 and r['bottom']==0 for r in stat['rows']))
            self.assertEqual(stat['files'],1)
            self.assertIn('unverified',stat['unit'])
if __name__=='__main__':unittest.main()