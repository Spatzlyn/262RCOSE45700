import csv,io,json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout
import dsik_t2_scan as scan
from test_dsik_track2 import make_video

class Scan(unittest.TestCase):
    def test_scan(self):
        with tempfile.TemporaryDirectory() as temp,patch.object(scan.intake,'ROOT',Path(temp)/'intake'):
            base=Path(temp);old=base/'old';old.mkdir()
            with scan.intake.OLD.open(encoding='utf-8-sig') as f:
                for i,r in enumerate(csv.DictReader(f)):
                    (old/(r['파일명']+'.mp4')).write_text(str(i))
            clip='bb_1_123456_pedestrian_111_234'
            video=base/'test.mp4';make_video(video)
            zips=[]
            for i in range(2):
                b=io.BytesIO()
                with zipfile.ZipFile(b,'w') as z:
                    if i:z.write(video,clip+'.mp4')
                    else:z.writestr(clip+'/sample.json',json.dumps(dict(
                        sequence_frame_number=15,objects=[dict(category='pedestrian',bbox=[2,3,50,40])])))
                zips.append(b.getvalue())
            src=base/'track2_bundle.zip'
            with zipfile.ZipFile(src,'w') as z:
                for n,data in zip(scan.upload.NAMES,zips):z.writestr('1.Training/'+n,data)
            h=scan.sha(src);work=base/'intake'
            for _ in range(2):
                buf=io.StringIO()
                with redirect_stdout(buf):scan.index_bundle(base,work,old)
                self.assertIn('READY 검토 후보 영상 1',buf.getvalue())
                self.assertEqual(scan.sha(src),h)
            self.assertEqual(len(scan.read(work/'inventory.json')['items']),1)
            with zipfile.ZipFile(src,'a') as z:z.writestr('other','other')
            with self.assertRaises(ValueError):scan.index_bundle(base,work,old)

    def test_report(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)
            row=dict(split='dev',model='fixture',arm='single',n=2,select=1,loc50=.5,joint=.5,iou=.5)
            scan.save(p/'summary.json',dict(incidents=1,times=2,origins={'new':4},task_responses=4,
                summary=[dict(row,subset='all'),dict(row,subset='multiple')]))
            buf=io.StringIO()
            with redirect_stdout(buf):scan.paired(p)
            self.assertIn('fixture single 2/2 1/2 1/2 0.500 1/2',buf.getvalue())
if __name__=='__main__':unittest.main()