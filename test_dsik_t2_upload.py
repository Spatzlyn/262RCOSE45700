from pathlib import Path
import unittest,tempfile,io,zipfile,subprocess,sys,urllib.request,urllib.error
import dsik_t2_upload as up

def make_zip(suffix):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:z.writestr('test'+suffix,b'payload')
    return b.getvalue()

class TestTransfer(unittest.TestCase):
    def test_upload(self):
        with tempfile.TemporaryDirectory() as dst:
            root=Path(dst)
            with subprocess.Popen([sys.executable,'-u','-c','import sys;from dsik_t2_upload import *;serve(Path(sys.argv[1]),0)',dst],stdout=subprocess.PIPE,text=True) as p:
                self.addCleanup(p.kill)
                try:
                    p.stdout.readline()
                    link=p.stdout.readline().strip()
                    def request(path,data=None,site='same-origin'):
                        req=urllib.request.Request(urllib.parse.urljoin(link,path),data=data,method='PUT' if data is not None else 'GET',headers={'Content-Type':'application/octet-stream','Sec-Fetch-Site':site})
                        try:
                            with urllib.request.urlopen(req,timeout=4) as r:return r.status,r.read()
                        except urllib.error.HTTPError as e:return e.code,b''
                    self.assertEqual(request('/')[0],404)
                    self.assertIn(up.NAMES[1].encode(),request('')[1])
                    self.assertEqual(request('z2',b'bad')[0],404)
                    self.assertEqual(request('z0',b'bad')[0],422)
                    self.assertEqual(request('z0',make_zip('.mp4'))[0],422)
                    self.assertEqual(request('z0',make_zip('.json'),'cross-site')[0],403)
                    self.assertEqual(list(root.iterdir()),[])
                    self.assertEqual(request('z0',make_zip('.json'))[0],200)
                    self.assertEqual(request('z0',make_zip('.json'))[0],409)
                    self.assertIn(b'[true, false]',request('')[1])
                    self.assertEqual(request('z1',make_zip('.mp4'))[0],200)
                    self.assertEqual(p.wait(timeout=3),0)
                    self.assertIn('UPLOAD_COMPLETE',p.stdout.read())
                    self.assertCountEqual([x.name for x in root.iterdir()],up.NAMES)
                    up.serve(root,0)
                finally:
                    if p.poll() is None:p.kill()
if __name__=='__main__':unittest.main()
