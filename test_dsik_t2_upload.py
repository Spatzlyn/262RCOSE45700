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

    def test_whole_zip_over_http(self):
        import unicodedata
        def pack(items):
            b=io.BytesIO()
            with zipfile.ZipFile(b,'w',compression=zipfile.ZIP_DEFLATED) as z:
                for k,v in items:z.writestr(k,v)
            return b.getvalue()
        first,second=make_zip('.json'),make_zip('.mp4')
        top='095.교통사고 영상 데이터/01.데이터/1.Training/'
        a=top+'라벨링데이터_231108_add/'+unicodedata.normalize('NFD',up.NAMES[0])
        b=top+'원천데이터_231108_add/'+up.NAMES[1]
        with tempfile.TemporaryDirectory() as dst:
            root=Path(dst)
            with subprocess.Popen([sys.executable,'-u','-c','import sys;from dsik_t2_upload import *;serve(Path(sys.argv[1]),0)',dst],stdout=subprocess.PIPE,text=True) as p:
                try:
                    p.stdout.readline();link=p.stdout.readline().strip()
                    with urllib.request.urlopen(link,timeout=3) as page:
                        html=page.read().decode()
                        self.assertNotIn('@@',html)
                        self.assertIn('묶음 ZIP',html)
                    def put(files):
                        req=urllib.request.Request(link+'bundle',data=pack(files),method='PUT',headers={'Content-Type':'application/octet-stream','Sec-Fetch-Site':'same-origin'})
                        try:
                            with urllib.request.urlopen(req,timeout=4) as r:return r.status
                        except urllib.error.HTTPError as e:return e.code
                    self.assertEqual(put([(a,first)]),422)
                    self.assertEqual(put([(a,first),(b,b'broken')]),422)
                    self.assertEqual(put([(a,first),(b,second),('duplicate/'+b,second)]),422)
                    self.assertEqual(put([(a,first),(b+'.part0',second[:10]),(b+'.part2',second[10:])]),422)
                    self.assertFalse(list(root.iterdir()))
                    self.assertEqual(put([(a,first),(b,second),('../ignore.txt',b'not a dataset')]),200)
                    self.assertEqual(p.wait(timeout=3),0)
                    self.assertIn('UPLOAD_COMPLETE',p.stdout.read())
                    self.assertCountEqual([x.name for x in root.iterdir()],up.NAMES)
                    self.assertEqual((root/up.NAMES[0]).read_bytes(),first)
                    self.assertEqual((root/up.NAMES[1]).read_bytes(),second)
                finally:
                    if p.poll() is None:p.kill()

    def test_expanded_and_split(self):
        clip='bb_1_999999_pedestrian_121_123'
        with tempfile.TemporaryDirectory() as dst:
            work=Path(dst);src=work/'095.교통사고 영상 데이터 (2).zip'
            with zipfile.ZipFile(src,'w') as z:
                z.writestr('folder/'+clip+'/'+clip+'_001.json',b'{}')
                z.writestr('folder/'+clip+'.mp4',b'test')
                z.writestr('../bad.mp4',b'skip')
            parts=up.stage_bundle(src,work,[False,False])
            self.assertEqual([k[1] for k in parts.values()],[1,1])
            with zipfile.ZipFile(parts[1][0]) as video:self.assertEqual(video.namelist(),[clip+'.mp4'])
            (work/'next').mkdir()
            stream=make_zip('.mp4')
            with zipfile.ZipFile(src,'w') as z:
                z.writestr(up.NAMES[1]+'.part1',stream[15:])
                z.writestr(up.NAMES[1]+'.part0',stream[:15])
            parts=up.stage_bundle(src,work/'next',[True,False])
            self.assertEqual(list(parts),[1])
            self.assertEqual(parts[1][0].read_bytes(),stream)

    def test_browser_selection(self):
        import json,shutil
        if not shutil.which('node'):self.skipTest('node unavailable')
        script=up.PAGE.split('<script>')[1].split('</script>')[0].replace('@@FILES@@',json.dumps(up.NAMES)).replace('@@DONE@@','[false,false]').replace('@@MAX@@',str(up.BUNDLE_LIMIT))
        harness="""
const assert=require('node:assert/strict');
const store={},document={getElementById:id=>store[id]??={append(){}},createElement:()=>({})};
let sent=[];
class XMLHttpRequest{upload={};open(method,path){sent.push(path)} setRequestHeader(){} send(f){this.status=200;this.onload()}}
"""
        exercise="""
(async()=>{
const file=name=>({name,size:2100000000});
pick.files=[file('095.교통사고 영상 데이터 (2).zip')];pick.onchange();
assert.equal(go.disabled,false);assert.match(msg.textContent,/묶음 ZIP 선택 완료/);
await go.onclick();assert.deepEqual(sent,['bundle']);assert.match(msg.textContent,/전송 완료/);
})().catch(e=>{console.error(e);process.exitCode=1})
"""
        subprocess.run(['node','-e',harness+script+exercise],check=True)
if __name__=='__main__':unittest.main()
