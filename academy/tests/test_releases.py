from test_academy import Installation as Base
from unittest.mock import patch
import unittest,datetime as dt,json,pathlib,tempfile
from tools import monthly
from tools.coverage import reconcile
from core import ROOT,load,read
import server as S

class More(unittest.TestCase):
    setUp=Base.setUp
    call=Base.call
    spec=Base.spec
    row=Base.row
    new=Base.new
    decision=Base.decision
    def test_roster(self):
        manager=self.call('manager','export')
        roster=[dict(learner='learner',paths='All staff+Dispatcher',due='2025-01-01'),dict(learner='missing',paths='Platform',due='2025-01-01')]
        r=reconcile(manager,roster,self.cat)
        self.assertEqual(r['required'],10)
        self.assertEqual(r['counts']['Identity absent'],5)
        self.assertEqual(r['counts']['Not assigned'],5)
        self.assertEqual(r['overdue'],10)
        self.assertEqual(r['unmappedActiveAccounts'],['other'])
    def test_dispute(self):
        ref=self.new()
        d=dict(id=ref,human=True,disputed=['SC01'],reason='Evidence unavailable in the source system')
        self.call('reviewer','returnAudit',d)
        audit=self.spec()
        for v in audit['rows'].values():v['state']='Met'
        case=self.call('auditor','audit',audit)['id']
        r=self.row(case,'audit')
        self.assertEqual(r['rows']['SC01']['state'],'Partial')
        self.assertEqual(r['rows']['SC01']['severity'],'Critical')
        self.call('reviewer','review',self.decision(case,()),200)
        self.assertEqual(self.row(case,'audit')['status'],'Held')
    def test_replay(self):
        ref=self.new()
        self.call('reviewer','review',self.decision(ref))
        a=self.row(ref,'audit')
        facts={c['signal']:True for c in self.cat['controls'].values()}
        data=dict(id=ref,policyRev=a['policyRev'],fixture='test',facts=facts|{'upstream':True,'mandateLive':False})
        res=self.call('operator','rehearse',data)
        self.assertEqual(res['baseline']['decision'],'No additional block')
        self.assertEqual(res['candidate']['decision'],'Block')
        self.assertEqual(self.row(ref,'audit')['status'],'Approved for replay')
    def test_monthly(self):
        old=load()['edition']
        following=(dt.date.fromisoformat(old['reviewed']).replace(day=28)+dt.timedelta(days=7)).replace(day=3)
        stage=self.db.parent/'next'
        with patch.object(monthly,'date',return_value=following.isoformat()),patch('core.today',return_value=following):
            monthly.begin(stage,'editor')
            def store(name,d):(stage/name).write_text(json.dumps(d),encoding='utf-8')
            v=read(stage/'edition.json')
            v.update(title='Review of the month',updates=[dict(date=v['reviewed'],title='Practice review',source='RMF',status='No material change',lesson='Repeat the receiver-side control with a second independent team.',course='AI01',controls=['SC01'])])
            store('edition.json',v)
            with self.assertRaises(ValueError):monthly.check(stage)
            rec=dict(editor='editor',reviewer='editor',standardReason='Checks remain appropriate',reassignment='No reassignment is needed',tested='Checked the workbook and retest',criticalReview='No unresolved critical issues',sourcesChecked=['RMF','AST','PAA','MCP','ASI','EDU','SSDF'])
            store('review.json',rec)
            with self.assertRaises(ValueError):monthly.check(stage)
            rec['reviewer']=''
            rec['criticalReview']=''
            store('review.json',rec)
            self.assertEqual(monthly.check(stage,preview=True)['mode'],'Human review pending')
            with self.assertRaises(ValueError):monthly.check(stage)
            rec['reviewer']='peer'
            rec['criticalReview']='No unresolved issues after review'
            store('review.json',rec)
            self.assertFalse(monthly.check(stage)['installed'])
            std=read(stage/'standard.json')
            std[1]['severity']='High'
            store('standard.json',std)
            with self.assertRaises(ValueError):monthly.check(stage)
    assign=Base.assign
    attempt=Base.attempt
    def test_early_renewal(self):
        import core as C
        add=dict(learners=['learner'],courses=['AI01'],due=C.date(1),renew=True)
        self.assign()
        attempt=self.attempt()
        self.call('learner','submit',attempt)
        self.call('reviewer','mark',dict(id=attempt['id'],turn=1,human=True,rubric=[True]*4,note='Fresh case evaluated in the lab',approve=True))
        self.assertEqual(self.call('manager','assign',add)['assigned'],0)
        with patch.object(S,'date',side_effect=lambda days=0:C.date(500 if days==self.cat['org']['dueDays'] else days)):
            self.assertEqual(self.call('manager','assign',add)['assigned'],1)
            self.assertEqual(self.call('manager','assign',add)['assigned'],0)
        roster=[dict(learner='learner',paths='Dispatcher',due=C.date(10))]
        export=self.call('manager','export')
        reviewed=reconcile(export,roster,self.cat)
        self.assertEqual(reviewed['completed'],1)
        row=next(x for x in reviewed['detail'] if x['course']=='AI01')
        self.assertIsNotNone(row['renewalInProgress'])
        self.assertEqual(row['reference'],attempt['id'])
        export['assignments'][-1]['attempts'][-1]['review']['criteria']={}
        with self.assertRaises(ValueError):reconcile(export,roster,self.cat)
    def test_profile(self):
        org=read(ROOT/'examples/northbank.json')
        c=load()
        self.assertNotEqual(c['courses']['AI01']['rev'],self.cat['courses']['AI01']['rev'])
        self.assertNotIn('Dispatcher',c['edition']['paths'])
        org['overlays']['AI01']['correct']=[45]
        f=self.db.parent/'bad-profile.json'
        f.write_text(json.dumps(org))
        with self.assertRaises(ValueError):load(f)
del Base
