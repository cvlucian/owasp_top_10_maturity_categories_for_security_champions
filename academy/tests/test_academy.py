import io, os, sys, tempfile, unittest, copy
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server as S, core as C
from core import ROOT, load,read,quiz,json
from contextlib import closing
from build import build

class Installation(unittest.TestCase):
    def setUp(self):
        # Old releases must still be testable. Live services always use their own real clock.
        when=read(ROOT/'content/edition.json')['reviewed']
        for setting in (patch.object(C,'today',return_value=C.dt.date.fromisoformat(when)),
                        patch.object(C,'now',return_value=when+'T09:00:00+00:00'),
                        patch.object(S,'now',return_value=when+'T09:00:00+00:00')):
            setting.start()
            self.addCleanup(setting.stop)
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db=Path(temp.name)/'state.db'
        self.env=patch.dict(os.environ,SC_DB=str(self.db),SC_PROFILE=str(ROOT/'examples/northbank.json'),SC_PROXY_SECRET='')
        self.env.start()
        self.addCleanup(self.env.stop)
        S.init(self.db)
        self.keys={r:S.provision(self.db,r,r) for r in S.ROLES}
        self.keys['other']=S.provision(self.db,'other','learner')
        self.cat=load(os.environ['SC_PROFILE'])
    def call(self,actor,op='state',data=None,status=200,headers=None):
        body=json.dumps({'op':op,'data':data or {}}).encode()
        env={'PATH_INFO':'/api','REQUEST_METHOD':'POST','CONTENT_TYPE':'application/json','CONTENT_LENGTH':len(body),
             'HTTP_AUTHORIZATION':'Bearer '+self.keys.get(actor,''),'wsgi.input':io.BytesIO(body)}
        env.update(headers or {})
        answers=[]
        result=json.loads(b''.join(S.application(env,lambda s,h:answers.append(int(s.split()[0])))))
        self.assertEqual(answers,[status],(actor,op,str(result)[:200]))
        return result
    def assign(self):
        return self.call('manager','assign',dict(learners=['learner'],courses=['AI01'],due=C.date(3)))['assigned']
    def row(self,id,kind='assignment'):
        with closing(S.connect(self.db)) as db:return S.get(db,kind,id)
    def attempt(self,good=True):
        a=self.call('learner')['tasks'][0]
        stored=self.row(a['id'])
        qs=quiz(self.cat['courses'][a['course']],stored['seed'],True)
        ans=[q['correct'] for q in qs]
        if not good:ans[0]=[(ans[0][0]+1)%3]
        return dict(id=a['id'],turn=len(a['attempts']),rev=a['rev'],answers=ans,work='I confirmed the passenger route with the duty dispatcher and checked the receiving record.',proof='Case-14',ack=True)
    def spec(self):
        return dict(asset='Bus',owner='service',build='B1',standardRev=self.cat['standardRev'],rows={
            k:dict(state='Failed' if k=='SC02' else 'Partial' if k=='SC12' else 'Met',critical=False,evidence='sample-'+k) for k in self.cat['controls']})
    def new(self):
        return self.call('auditor','audit',self.spec())['id']
    def decision(self,ref,which=('SC02','SC12')):
        return dict(id=ref,human=True,record='Review-901',decisions={k:dict(action='Adopt' if k in which else 'Defer',reason='Human checked the supporting record') for k in C.gaps(self.row(ref,'audit'))})
    def apply(self,id):
        a=self.row(id,'audit')
        self.call('operator','apply',dict(id=id,policyRev=a['policyRev'],change='CHG1'))
        return dict(id=id,human=True,policyRev=a['policyRev'],build=a['build'],record='Reference to independent before and after tests',results={k:dict(positive='yes'+k,negative='no'+k,ok=True) for k in a['select']})
    def test_audience(self):
        self.call('nobody',status=403)
        self.call('gateway',status=403)
        self.call('learner','assign',status=403)
        self.call('learner',headers={'HTTP_SEC_FETCH_SITE':'cross-site'},status=403)
        S.provision(self.db,'learner','learner',True)
        self.call('learner',status=403)
    def test_proxy(self):
        os.environ.update(SC_PROXY_SECRET='x'*40,SC_ORIGIN='https://academy.example')
        self.call('manager',status=403)
        good={'HTTP_X_SC_USER':'manager','HTTP_ORIGIN':os.environ['SC_ORIGIN'],'HTTP_X_SC_PROXY':os.environ['SC_PROXY_SECRET']}
        self.assertEqual(self.call('learner',headers=good)['role'],'manager')
        self.call('learner',headers=good|{'HTTP_ORIGIN':'https://untrusted.example'},status=403)
        self.call('learner',headers=good|{'HTTP_X_SC_USER':'unknown'},status=403)
    def test_training(self):
        self.assertEqual(self.assign(),1)
        self.assertEqual(self.assign(),0)
        a=self.attempt(False)
        self.assertFalse(self.call('learner','submit',a)['passed'])
        self.call('learner','submit',a,status=400)
        b=self.attempt()
        self.call('other','submit',b,status=400)
        self.call('learner','submit',b|{'ack':False},status=400)
        self.call('learner','submit',b|{'answers':[[9]]},status=400)
        self.assertTrue(self.call('learner','submit',b)['passed'])
        mark=dict(id=a['id'],turn=2,human=True,rubric=[True]*4,note='Observed all criteria',approve=True)
        self.call('learner','mark',mark,status=403)
        self.call('reviewer','mark',mark|{'rubric':[False]*4},status=400)
        self.call('reviewer','mark',mark|{'approve':False})
        self.call('learner','submit',self.attempt())
        self.call('reviewer','mark',mark,status=400)
        self.call('reviewer','mark',mark|{'turn':3})
        record=self.call('manager','export')['assignments'][0]
        self.assertEqual(record['state'],'Complete')
        self.assertEqual(len(record['attempts']),3)
        self.assertNotIn('seed',record)
        self.assertEqual(self.call('other','export')['assignments'],[])
        with patch.object(C,'date',return_value=record['expires']):
            self.assertEqual(C.progress(record,self.cat),'Expired')
        self.assertEqual(C.progress(record,load()),'Superseded')
    def test_request(self):
        f=dict(topic='Practice consent',format='Mentor',budget='Available',language='English',outcome='Show the retained route')
        self.call('learner','request',f)
        ref=self.call('other','request',f|{'budget':'Zero'})['id']
        self.call('other','request',f,status=400)
        self.assertEqual(len(self.call('learner')['needs']),1)
        self.assertEqual(self.call('manager')['needs'][0]['id'],ref)
        d=dict(id=ref,plan='Practice session on agreed day',owner='coordinator',stage='Delivered')
        self.call('learner','match',d,403)
        self.call('manager','match',d,400)
        for stage in ['Matched','Scheduled','Delivered']:
            self.call('manager','match',d|{'stage':stage})
        self.assertEqual(len(self.call('other')['needs'][0]['updates']),3)
    def test_every_course(self):
        for c in self.cat['courses'].values():
            for seed in range(16):
                public=quiz(c,seed)
                self.assertTrue(all('correct' not in q and 'why' not in q for q in public))
                sol=[q['correct'] for q in quiz(c,seed,True)]
                self.assertEqual(C.grade(c,seed,sol)['score'],100)
                bad=copy.deepcopy(sol)
                bad[0]=[(bad[0][0]+1)%3]
                self.assertFalse(C.grade(c,seed,bad)['passed'])
    def test_no_answers_in_hosted_catalogue(self):
        self.assign()
        state=self.call('learner')
        self.assertNotIn('"correct":',C.canonical(state))
        self.assertNotIn('"questions":',C.canonical(self.call('other')))
        self.assertIn('Dispatcher',state['edition']['paths'])
        self.assertEqual(len(state['courses']['AI01']['questions']),5)
    def test_scope(self):
        d=self.spec()
        self.call('learner','audit',d,403)
        self.call('auditor','audit',d|{'prompt':'untrusted'},400)
        self.call('auditor','audit',d|{'standardRev':'unknown'},400)
        d['rows']['SC01']['evidence']=''
        self.call('auditor','audit',d,400)
        del d['rows']['SC01']
        self.call('auditor','audit',d,400)
    def test_critical(self):
        ref=self.new()
        choice=self.decision(ref,('SC12',))
        self.call('auditor','review',choice,403)
        self.call('reviewer','review',choice|{'human':False},400)
        self.call('reviewer','review',choice|{'decisions':{}},400)
        self.call('operator','apply',dict(id=ref),400)
        self.call('reviewer','review',choice)
        self.assertEqual(self.row(ref,'audit')['status'],'Held')
        self.call('operator','apply',dict(id=ref),400)
        self.call('auditor','audit',self.spec(),400)
        self.call('reviewer','review',self.decision(ref))
        a=self.row(ref,'audit')
        self.assertEqual(a['replay']['changed'],['SC02','SC12'])
        self.assertEqual(len(a['replay']['tests']),len(self.cat['controls'])+2)
        self.call('operator','apply',dict(id=ref,policyRev='wrong',change='ticket'),400)
        test=self.apply(ref)
        facts={c['signal']:True for c in self.cat['controls'].values()}
        d=dict(asset='bus',build='B1',policyRev=a['policyRev'],facts=facts|{'upstream':True})
        self.assertEqual(self.call('gateway','evaluate',d)['decision'],'Block')
        self.call('operator','verify',test,403)
        self.call('verifier','verify',test|{'human':False},400)
        self.call('verifier','verify',test|{'results':{}},400)
        self.call('verifier','verify',test)
        self.assertEqual(self.call('gateway','evaluate',d)['decision'],'No additional block')
        for signal in d['facts']:
            self.assertEqual(self.call('gateway','evaluate',d|{'facts':d['facts']|{signal:False}})['decision'],'Block')
        self.call('gateway','evaluate',d|{'facts':{'upstream':True}},400)
        self.assertEqual(self.call('gateway','evaluate',d|{'build':'B2'})['decision'],'Block')
        self.assertEqual(self.call('auditor')['audits'][0]['summary']['remaining'],[])
        self.call('operator','rollback',dict(id=ref,reason='Withdraw this policy'))
        self.assertEqual(self.call('gateway','evaluate',d)['decision'],'Block')
        fresh=self.spec()
        for x in fresh['rows'].values():x['state']='Met'
        new=self.call('auditor','audit',fresh)['id']
        self.assertEqual(C.critical(self.row(new,'audit')),['SC02','SC12'])
    def test_independent(self):
        ref=self.call('auditor','audit',self.spec()|{'owner':'reviewer'})['id']
        self.call('reviewer','review',self.decision(ref),400)
    def test_bad_retest(self):
        ref=self.new()
        self.call('reviewer','review',self.decision(ref))
        test=self.apply(ref)
        test['results']['SC02']['ok']=False
        self.call('verifier','verify',test)
        a=self.row(ref,'audit')
        self.assertEqual(a['status'],'Rolled back')
        self.assertEqual(C.summary(a,self.cat)['critical'],['SC02'])
    def test_deferred_high(self):
        ref=self.new()
        self.call('reviewer','review',self.decision(ref,('SC02',)))
        self.call('verifier','verify',self.apply(ref))
        self.assertEqual(self.call('reviewer')['audits'][0]['summary']['remaining'],['SC12'])
    def test_staleness(self):
        self.assign()
        with patch.object(S,'date',return_value='2101-02-15'):
            self.call('learner','submit',self.attempt(),400)
            self.call('manager','assign',{},400)
    def test_archive(self):
        self.assign()
        with closing(S.connect(self.db)) as db:
            self.assertTrue(S.history(db))
            with self.assertRaises(S.sqlite3.IntegrityError):db.execute("DELETE FROM history")
    def test_offline(self):
        dest=self.db.with_suffix('.html')
        build(dest)
        html=dest.read_text()
        self.assertIn("connect-src 'none'",html)
        self.assertNotIn('Northbank',html)
        self.assertNotIn('<script src=',html)
        self.assertNotIn('localStorage',html)

if __name__=='__main__':unittest.main()
