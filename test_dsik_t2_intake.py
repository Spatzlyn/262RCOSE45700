"""Local-only tests for review and source/answer isolation."""
import tempfile, csv, unittest, zipfile,json
from pathlib import Path
from unittest.mock import patch
import dsik_t2_intake as w
import dsik_track2 as d
from test_dsik_track2 import make_video
class TestIntake(unittest.TestCase):
    def test_event(self):
        a=dict(times=[0,.2,1,2,2.5],sha='x',boxes={'1':[[0,0,5,9]],'2':[[0,0,3,4]],'4':[[0,0,1,2]]})
        self.assertEqual(w.eligible(a,4),['1','2'])
        z=dict(sha='x',domain='local',contact=4,distinct=True,targets={'1':1,'2':'invisible'})
        w.validate(a,z)
        with self.assertRaises(ValueError):w.validate(a,dict(z,targets={'1':1}))
        with self.assertRaises(ValueError):w.validate(a,dict(z,distinct=False))
        with self.assertRaises(ValueError):w.validate(a,dict(z,targets={'1':2,'2':1}))
        with self.assertRaises(ValueError):w.validate(a,dict(z,targets={'1':True,'2':1}))
    def test_import(self):
        with tempfile.TemporaryDirectory() as dr:
            root=Path(dr);old=root/'old';src=root/'src';old.mkdir();src.mkdir()
            names=[r['파일명'] for r in csv.DictReader(w.OLD.open(encoding='utf-8-sig'))]
            for i,name in enumerate(names):(old/(name+'.mp4')).write_text(str(i))
            temp=root/'v.mp4';make_video(temp)
            stem='bb_1_999999_pedestrian_121_123'
            with zipfile.ZipFile(src/'TS_차대보행자_영상_횡단보도없음.zip','w') as z:
                z.write(temp,'sub/'+stem+'.mp4')
                z.writestr('../../badfile','should never be extracted')
            with zipfile.ZipFile(src/'TL_차대보행자_이미지_횡단보도없음.zip','w') as z:
                for k in [1,20,30,33,49]:
                    f=dict(sequence_frame_number=k,video_file_name=stem+'.mp4',objects=[
                        dict(bbox=[1,3,70,92],category='pedestrian',isObjectA=True),
                        dict(bbox=[11,6,10,10],category='pedestrian',isObjectA=False)])
                    z.writestr(stem+'/'+str(k)+'.json',json.dumps(f))
            with patch.object(w,'ROOT',root/'work'):
                w.index(src,old)
                self.assertFalse((root/'badfile').exists())
                a=w.read(w.ROOT/'inventory.json')['items'][0]
                self.assertEqual(len(w.preview(a['path'],a['sha'])),60)
                self.assertEqual(w.eligible(a,33),['20','30'])
                w.save(w.ROOT/'decisions'/(stem+'.json'),dict(sha=a['sha'],domain='local',contact=33,distinct=True,
                    targets={'20':1,'30':2}))
                w.seal('local')
                out=w.ROOT/'sealed_local'
                manifest=(out/'input_all.json').read_text()
                for key in ['isObjectA','target_candidate','target_box','event_time','contact']:
                    self.assertNotIn(key,manifest)
                rows=d.records(out)
                self.assertEqual(len(rows),2)
                for row in rows:
                    seq,marked=d.frames(row);self.assertLess(seq[-1][1],row[3]['event_time_s'])
                with self.assertRaises(ValueError):w.seal('local')
if __name__=='__main__':unittest.main()
