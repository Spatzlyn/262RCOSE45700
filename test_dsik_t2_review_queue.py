import tempfile,unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
import dsik_t2_review_queue as q
from dsik_t2_review_queue import d
from test_dsik_track2 import make_video

class Review(unittest.TestCase):
    def test_batches(self):
        items=[dict(clip=str(j),similar=['0'] if j==17 else []) for j in range(263)]
        groups=q.blocks(items)
        self.assertEqual(groups,q.blocks(items[::-1]))
        self.assertEqual([len(g) for g in groups],[25]*10+[13])
        unique={a['clip']:a for g in groups for a in g}
        self.assertEqual(len(unique),263);self.assertEqual(unique['0']['similar'],['17'])
        page=q.page(1)
        self.assertIn("verified:true",page)
        self.assertNotIn('source_single_v1',page)
    def test_full_batch(self):
        with tempfile.TemporaryDirectory() as td,ExitStack() as stack:
            root=Path(td);src=root/'intake';cache=src/'cache';stem='bb_1_123456_pedestrian_121_123'
            lab=cache/stem;lab.mkdir(parents=True)
            fp=cache/(stem+'.mp4');make_video(fp)
            box=[40,24,120,72]
            d.save(lab/'a.json',dict(sequence_frame_number=10,objects=[dict(category='pedestrian',bbox=[40,24,80,48],isObjectA=True)]))
            item=dict(clip=stem,path=str(fp),sha=d.sha(fp),similar=[],size=[160,96],
                      times=[k/15 for k in range(60)],boxes={'10':[box]})
            d.save(src/'inventory.json',dict(items=[item]))
            for k,v in [('BASE',root),('IN',src),('ROOT',root/'batches')]:
                stack.enter_context(patch.object(q,k,v))
            stack.enter_context(patch.object(q.intake,'ROOT',src))
            folder,items=q.batch(1)
            self.assertEqual(d.read(folder/'inventory.json')['items'][0]['marks'],{'10':1})
            with self.assertRaises(ValueError):q.evaluate(folder,'local')
            record=dict(sha=item['sha'],domain='local',distinct=True,contact=30,targets={'10':1})
            d.save(folder/'decisions'/(stem+'.json'),record)
            with self.assertRaises(ValueError):q.evaluate(folder,'local')
            d.save(folder/'decisions'/(stem+'.json'),dict(record,verified=True))
            d.save(root/'config.json',{})
            stack.enter_context(patch.object(d,'CK',{m:root for m in d.MODELS}))
            stack.enter_context(patch.object(d,'gpu_free'))
            def infer(img,q):
                txt='{"selected_pedestrian":{"box_2d":[250,250,750,750]}}' if q==d.BOX else '{"target_id":1}'
                return chr(96)*3+'json\n'+txt+'\n'+chr(96)*3
            stack.enter_context(patch.object(d,'engine',return_value=infer))
            def worker(cmd,check):
                d.run(d.records(Path(cmd[cmd.index('--extra')+1])),Path(cmd[cmd.index('--out')+1]),cmd[cmd.index('--model')+1])
            stack.enter_context(patch.object(q.subprocess,'run',side_effect=worker))
            q.evaluate(folder,'local')
            inp=(folder/'sealed_local/input_all.json').read_text()
            self.assertTrue(all(k not in inp for k in ['contact','marks','verified','target_','isObjectA']))
            report=d.read(folder/'scores_local/reviewed_metrics.json')
            self.assertEqual(report['frames'],1)
            self.assertTrue(all(x['joint']==1 and x['old_joint']==0 for x in report['detail']))
if __name__=='__main__':unittest.main()