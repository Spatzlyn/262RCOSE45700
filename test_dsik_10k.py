"""Synthetic CPU checks only. No AI Hub or model credentials needed.
Run python3 -m unittest test_dsik_10k. Pillow is needed for the resume test.
"""
from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest

import dsik_10k as job
import dsik_inventory as inv

class TestDiagnostic(unittest.TestCase):
    def example(self, boxes):
        return dict(images=[dict(id=1,width=100,height=100,file_name='image_F/x.png')],
                    png_filename='x.png', category=[dict(id=1),dict(id=3)],
                    annotations=[dict(category_id=1,image_id=1,bbox=b,id=i) for i,b in enumerate(boxes)])

    def test_six_choices(self):
        self.assertEqual([inv.classify(v) for v in [[],[.49],[.50],[.1,.3],[.5,.7],[.45,.55]]],list(range(6)))
        d=self.example([[47,0,6,10],[3,3,3,6]])
        self.assertEqual(inv.label(d,'x.png',100,100)['gt'],5)
        self.assertTrue(inv.label(d,'x.png',100,100)['small'])
        d['annotations'][1]['category_id']=3
        self.assertEqual(inv.label(d,'x.png',100,100)['gt'],2)

    def test_label_errors(self):
        d=self.example([[0,0,10,10]])
        self.assertFalse(inv.label(d,'x.png',100,100)['small'])
        for args in [('wrong.png',100,100),('x.png',101,100)]:
            with self.assertRaises(ValueError):
                inv.label(d,*args)
        d['annotations'][0]['bbox']=[11,20,91,93]
        with self.assertRaises(ValueError):
            inv.label(d,'x.png',100,100)

    def test_denominators(self):
        scores=job.evaluate([(0,0),(1,1),(5,1),(3,0),(4,4),(2,0)])
        self.assertEqual(list(scores.values()),[[4,6],[3,6],[3,6],[3,6],[1,3],[1,3],[1,1],[2,5],[0,1],[5,6]])
        self.assertEqual(list(job.evaluate([(0,0)]).values())[4],[0,0])

    def test_resume_exclusions_and_lock(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as temp,redirect_stdout(io.StringIO()):
            root=Path(temp)
            (root/'images').mkdir()
            run=root/'result'
            data=[]
            for i in range(8):
                path=root/'images'/f'{i}.png'
                Image.new('RGB',(32,32),(i,0,0)).save(path)
                data.append(dict(path=path.name,size=path.stat().st_size,mtime_ns=path.stat().st_mtime_ns,
                                 gt=i if i<6 else None,crowd=i==6,small=False,pool='example',image_sha256=''))
            calls=[]
            def dummy(im):
                i=im.getpixel((0,0))[0]
                calls.append(i)
                return dict(pred=min(i,4),top_digit=0,scores=[0.]*6)
            job.infer(data,run,dummy,root,limit=2)
            self.assertIsNone(job.report(data,run))
            job.infer(data,run,dummy,root)
            summary=job.report(data,run)
            self.assertEqual((summary['photos'],summary['scored']),(8,6))
            job.infer(data,run,dummy,root)
            self.assertEqual(len(calls),8)
            self.assertEqual(summary,job.report(data,run))
            with self.assertRaises(ValueError):
                inv.freeze(run/'summary.json',b'changed')

if __name__=='__main__':
    unittest.main()
