import unittest,json
from pathlib import Path
from validate import check
class Tests(unittest.TestCase):
    def setUp(self):
        self.f=json.loads(Path('examples/examination.json').read_text())
        self.r={r['id']:r for r in self.f['records']}
    def test_all(self):
        for p in Path('examples').glob('*.json'):
            self.assertEqual(check(json.loads(p.read_text()))[0],[])
    def test_flags(self):
        self.assertEqual(check(self.f),([],['revoked x','over_limit_no_approval x']))
    def test_clean(self):
        self.f['records'].remove(self.r['stop'])
        self.r['grant']['data']['limit_minor']=12500000
        self.assertEqual(check(self.f),([],[]))
    def test_broken(self):
        for key,value in [('decision','firm'),('approval','absent'),('status','invented'),('amount_minor',-1)]:
            self.setUp()
            self.r['x']['data'][key]=value
            self.assertTrue(check(self.f)[0])
    def test_clock(self):
        self.r['x']['at']='2026-02-31T00:00:00Z'
        self.assertTrue(check(self.f)[0])
    def test_duplicate(self):
        self.f['records'].append(self.r['stop'])
        self.assertTrue(check(self.f)[0])
    def test_counts(self):
        f=json.loads(Path('examples/periodic.json').read_text())
        f['report']['counts']['action']=0
        self.assertEqual(check(f)[0],['count action'])
    def test_late(self):
        self.f['records'].append(dict(self.r['e'],kind='approval',id='ok',data=dict(by='officer',decision='d',currency='USD',amount_minor=12500000)))
        self.r['x']['data']['approval']='ok'
        self.assertIn('approval_mismatch x',check(self.f)[1])
    def test_summary(self):
        f=json.loads(Path('examples/summary.json').read_text())
        f['records'].append(self.r['owner'])
        self.assertIn('summary_detail',check(f)[0])
