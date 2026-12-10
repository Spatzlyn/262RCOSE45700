import unittest,tempfile
from .improve_video import convert,decode
from .improve_photo import inspect
from .reliability import estimate
from .blind_review import compare,write,read,Path
class Checks(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(convert([100,200,500,800],200,100),[40,10,160,50])
        self.assertIsNone(convert([1,2,1001,5],100,100))
        self.assertIsNone(convert([100,2,1,5],100,100))
    def test_id(self):
        t={'candidate_ids':[1,2]}
        for x in ['true','3','1.0']:
            self.assertIsNone(decode('{"target_id":'+x+'}','select',t))
        self.assertEqual(decode('{"target_id":2}','select',t),2)
    def test_retry(self):
        p=dict(status='ok',output_text='{"R1":"P","R2":"U","R3":"A","objects":[]}')
        self.assertFalse(inspect(p)[0])
        p['output_text']=p['output_text'].replace('"P"','"A"')
        self.assertTrue(inspect(p)[0])
    def test_pair(self):self.assertEqual(estimate([0]*8)['hi'],0)
    def test_agreement(self):
        with tempfile.TemporaryDirectory() as td:
            o=Path(td);write(o/'new120.json',[dict(item_id='x')])
            def vote(name,v):return dict(reviewer=name,answers=dict(x=dict(decision='keep',R1=v,R2='A',R3='U')))
            compare(o,vote('a','A'),vote('b','P'))
            self.assertEqual(len(read(o/'agreement.json')['disagreements']),1)
            with self.assertRaises(ValueError):compare(o,vote('a','A'),vote('a','A'))
