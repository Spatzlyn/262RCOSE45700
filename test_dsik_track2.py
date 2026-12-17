"""Offline end-to-end checks with generated clips and a stub model."""
import unittest, tempfile
from pathlib import Path
from contextlib import redirect_stdout
import io
from unittest.mock import patch
from PIL import Image
import av
import dsik_track2 as d

def make_video(path):
    with av.open(str(path),'w') as container:
        stream=container.add_stream('mpeg4',rate=15)
        stream.width=160;stream.height=96;stream.pix_fmt='yuv420p'
        for k in range(60):
            frame=av.VideoFrame.from_image(Image.new('RGB',(160,96),(k*3,118,40)))
            for packet in stream.encode(frame):container.mux(packet)
        for packet in stream.encode():container.mux(packet)

class Test(unittest.TestCase):
    def test_frames(self):
        self.assertEqual(d.sample(list(range(13)),'3'),[0,6,12])
        self.assertEqual(d.sample(list(range(13)),'5'),[0,3,6,9,12])
        self.assertEqual(d.sample(list(range(2)),'3'),[0,1])
        self.assertEqual(d.sample(list(range(2)),'single'),[1])
    def test_parser(self):
        t=dict(width=160,height=96,candidate_ids=[1,2])
        self.assertIsNone(d.decode('{"target_id":1,"target_id":2}','select',t))
        self.assertIsNone(d.decode('{"target_id":true}','select',t))
        self.assertIsNone(d.decode('{"target_id":3}','select',t))
        self.assertIsNone(d.decode('{"box_2d":[0,0,400,1001]}','box',t))
        self.assertIsNone(d.decode('{"box_2d":[0,0,0,500]}','box',t))
        self.assertEqual(d.iou(None,[1,2,3,4]),0)
        self.assertEqual(d.iou([0,0,2,2],[0,0,2,1]),.5)
    def test_paired(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);out=root/'out';out.mkdir()
            ck=root/'weights';ck.mkdir();d.save(ck/'config.json',{})
            make_video(root/'clip.mp4')
            ts=[];refs=[]
            for ix in [2,29]:
                item=f'probe{ix}';b=[40,24,120,72]
                ts.append(dict(item_id=item,clip_id='clip',width=160,height=96,video_relpath='clip.mp4',
                    decision_frame_index=ix,decision_time_s=ix/15,candidate_ids=[1,2],
                    candidates=[dict(candidate_id=1,bbox_xyxy_px=b),dict(candidate_id=2,bbox_xyxy_px=[0,0,10,80])]))
                refs.append(dict(item_id=item,event_time_s=2.,target_candidate_ids=[1],target_box_xyxy_px=b))
            d.save(root/'input_all.json',dict(items=ts));d.save(root/'refs.json',refs)
            calls=[]
            def generate(images,q):
                calls.append(q)
                self.assertNotIn('clip.mp4',q)
                return '[{"box_2d":[250,250,750,750],"label":"person"}]' if q==d.BOX else '{"target_id":1}'
            with patch.object(d,'CK',{m:ck for m in d.MODELS}),patch.object(d,'gpu_free'),patch.object(d,'engine',return_value=generate):
                rows=d.records(root);meta=d.check(rows,out)
                self.assertEqual(meta['unique_calls'],24)
                for m in d.MODELS:d.run(rows,out,m)
                d.score(rows,out)
                self.assertEqual(len(calls),24)
                d.run(rows,out,'gemma3')
                self.assertEqual(len(calls),24)
                result=d.read(out/'summary.json')
                self.assertEqual(result['origins'],{'new':24,'same_frames':8})
                self.assertEqual(result['times'],2)
                self.assertTrue(all(r['joint']==1 and r['raw_loc50']==0 and r['bottom']==0 for r in result['summary']))
                refs[0]['event_time_s']=0
                d.save(root/'refs.json',refs)
                with self.assertRaises(ValueError):d.records(root)
                refs[0]['event_time_s']=2.
                d.save(root/'refs.json',refs)
                ts[0]['decision_time_s']=.3
                d.save(root/'input_all.json',dict(items=ts))
                with self.assertRaises(ValueError):d.check(d.records(root),out)

if __name__=='__main__':unittest.main()
