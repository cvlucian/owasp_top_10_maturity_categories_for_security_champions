import unittest,sys,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import ROOT,read,load,digest
from tools.demand import planning
from tools.walkthrough import walkthrough
class Practice(unittest.TestCase):
    def test_request_privacy(self):
        item={'id':'a','by':'private-learner','stage':'Requested','topic':'PRIVATE-TOPIC','outcome':'CASE-99','budget':'Zero','format':'Mentor','created':'2026-12-01'}
        report={'generated':'2026-12-22','requests':[item|{'id':str(i)} for i in range(7)]}
        self.assertEqual(planning(report)['byBudget']['Zero'],'Suppressed')
        report['requests']=[x|{'by':item['by']+str(i)} for i,x in enumerate(report['requests'])]
        report['requests'][0]['stage']='Delivered'
        report['requests'][1]['stage']='Closed'
        out=planning(report)
        self.assertEqual(out['byBudget']['Zero']['openRequests'],5)
        self.assertEqual(out['byFormat']['Mentor']['medianWholeWeeksSinceRegistration'],3)
        for raw in ['PRIVATE-TOPIC','CASE-99','private-learner']:self.assertNotIn(raw,json.dumps(out))
        with self.assertRaises(ValueError):planning(report,minimum=2)
    def test_company_replay(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/'review'
            walkthrough(out)
            def get(n):return read(out/(n+'.json'))['example']
            observed=get('receiver-replay')
            evidence=get('agent-evidence')['audits'][0]['attestation']
            self.assertEqual(evidence['policyRev'],observed['policyRev'])
            values={r['case']:r for r in observed['observations']}
            self.assertEqual(evidence['retest']['SC02']['negative'],'DEMO-'+digest(values['withdrawal']))
            self.assertTrue(values['missing-contact']['requiresFollowUp'])
            self.assertEqual(values['prior-refusal']['candidate']['receiverValue'],'Museum')
            self.assertEqual(get('decision-trace')['afterRollback']['decision'],'Block')
            self.assertEqual(get('held')['status'],'Held')
            self.assertEqual(get('coverage')['counts']['Identity absent'],5)
    def test_cross_references(self):
        cat=load()
        self.assertEqual(read(ROOT/'examples/minibus-audit.json')['standardRev'],cat['standardRev'])
        self.assertEqual(set(cat['courses']),set().union(*cat['edition']['paths'].values()))
        for code in cat['courses']:
            self.assertIn('| '+code+' |',(ROOT/'docs/transfer.md').read_text(encoding='utf8'))
        for control in cat['controls'].values():
            self.assertTrue(control['refs'])
            for code in control['refs']:self.assertIn(code[:3],cat['edition']['sources'])
