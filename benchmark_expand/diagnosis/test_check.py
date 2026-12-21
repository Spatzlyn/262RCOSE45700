import unittest
from benchmark_expand.diagnosis.dev import choose,plain,contact
from benchmark_expand.diagnosis.check import validate
class Checks(unittest.TestCase):
    def test_history(self):
        for n in range(1,100):
            for k in [3,5]:
                x=choose(list(range(n)),k)
                self.assertEqual(x,sorted(set(x)))
                self.assertEqual((x[0],x[-1],len(x)),(0,n-1,min(n,k)))
    def test_prompts(self):
        self.assertNotIn('0.20',plain)
        self.assertIn('좌우',plain)
        self.assertTrue(contact.startswith(plain))
    def test_format(self):
        a='{"R1":"A","R2":"U","R3":"P","objects":[]}'
        def ok(s):return validate(dict(status='ok',output_text=s))['valid']
        self.assertTrue(ok(a))
        self.assertTrue(ok('```json\n'+a+'\n```'))
        self.assertFalse(ok(a+' extra'))
        self.assertFalse(ok(a.replace('"R1":','"R1":"P","R1":')))
        self.assertFalse(ok(a.replace('"A"','"P"')))
