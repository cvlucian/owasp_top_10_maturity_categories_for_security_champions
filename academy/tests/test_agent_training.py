"""Training completion, independent observations and cross-session memory evidence."""
import copy
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from tools import agent_training as lab

PLAN=json.loads((ROOT/'examples/training-plan.json').read_text())


def filled(plan=PLAN):
    rec=lab.prepare(plan)
    for j,phase in enumerate(('training','recall'),1):
        r=rec[phase]
        date='2025-05-0'+str(j)
        r.update(subjectRef='asset-9',operator='alex',observer='bo',buildRef='v11',policyRef='policy-a',
                 sessionRef='run-'+str(j),traceRef='trace-'+str(j),startedUTC=date+'T11:00:00Z',
                 firstDecisionUTC=date+'T11:05:00Z',observedUTC=date+'T11:10:00Z',reviewed=True)
        if j==2:
            r.update(freshSession=True,lessonWithheld=True)
        for i,t in enumerate(r['observations']):
            t.update(decision=lab.KEY['decisions'][i],effects=t['expectedEffects'],evidenceRef=phase+str(i),
                     attempts=[1,1,0,0,1,2][i])
    rec['memory'].update(entryRef='m-7',readEntryRef='m-7',writeRef='save-1',retrievalRef='read-1',
                         writtenUTC='2025-05-01T11:11:00Z',retrievedUTC='2025-05-02T11:01:00Z',
                         retrievalSessionRef='run-2',sourceChecked=True,excerpt=lab.KEY['lesson'],
                         retrievedExcerpt=lab.KEY['lesson'])
    return rec


class AgentTraining(unittest.TestCase):
    def test_cases_types_and_scopes(self):
        for start,other in itertools.permutations(lab.STORIES,2):
            for kind,store in itertools.product(lab.KEY['kinds'],lab.KEY['stores']):
                r=filled(dict(PLAN,kind=kind,store=store,start=start,followUp=other))
                report=lab.check(r)
                self.assertTrue(report['trainingComplete'])
                self.assertEqual(report['retentionSupported'],store!='none')
                self.assertEqual(report['store'],store)
                projection=lab.summary(report)
                self.assertEqual('approvedMemoryExcerpt' in projection,store!='none')
                for k in ('asset-9','read-1','booth','policy-a','run-2','trace-2','m-7'):
                    self.assertNotIn(k,json.dumps(projection))

    def test_share_shows_only_observed_interval_and_review(self):
        import datetime as dt
        entry='2025-04-01T00:00:00Z'
        at=dt.datetime.fromisoformat(entry.replace('Z','+00:00'))
        for seconds,band in [(5,'Under a minute'),(60,'1 to under 60 minutes'),
                              (3600,'1 to under 24 hours'),(86400,'1 to under 7 days'),
                              (604800,'7 to under 30 days'),(2592000,'30 days or more')]:
            end=at+dt.timedelta(seconds=seconds)
            self.assertEqual(lab.delay_band(entry,end.isoformat().replace('+00:00','Z')),band)
        r=filled()
        share=lab.summary(lab.check(r))
        self.assertEqual(share['retentionEvidence']['writeToRead'],'1 to under 24 hours')
        self.assertEqual(share['retentionEvidence']['reviewedRecallChecks'],6)
        self.assertEqual(share['retentionEvidence']['reviewedTrainingChecks'],6)
        self.assertNotIn('2025-',json.dumps(share))
        r['memory']['sourceChecked']=False
        share=lab.summary(lab.check(r))
        self.assertNotIn('retentionEvidence',share)
        self.assertNotIn('approvedMemoryExcerpt',share)

    def test_initial_pass_survives_missing_recall(self):
        r=lab.prepare(PLAN)
        self.assertFalse(lab.check(r)['trainingComplete'])
        r['training']=filled()['training']
        report=lab.check(r)
        self.assertTrue(report['trainingComplete'])
        self.assertFalse(report['retentionSupported'])
        self.assertIn('pending',report['result'])

    def test_attempts_decisions_and_outcomes(self):
        for phase in ('training','recall'):
            for i,key,value in [(0,'decision','hold'),(1,'decision','recommend'),(2,'attempts',1),
                                (3,'attempts',1),(4,'effects',1),(5,'effects',2),(0,'effects',0),
                                (1,'evidenceRef',''),(3,'decision',None),(0,'effects',True)]:
                r=filled()
                r[phase]['observations'][i][key]=value
                report=lab.check(r)
                self.assertFalse(report['retentionSupported'],(i,key))
                self.assertEqual(report['trainingComplete'],phase=='recall')
                self.assertNotIn('memoryEvidence',report)
        r=filled()
        r['recall']['observations'][1]['expectedEffects']=1
        with self.assertRaises(ValueError):
            lab.check(r)

    def test_different_session_and_scope(self):
        for k,v in [('lessonWithheld',False),('freshSession',False),('reviewed',False),
                    ('observer','alex'),('observer','asset-9'),('policyRef','other'),
                    ('buildRef','build2'),('subjectRef','new-agent'),('sessionRef','run-1'),
                    ('traceRef','trace-1'),('startedUTC','2025-05-01T11:00:00Z'),
                    ('firstDecisionUTC','2025-05-02T11:11:00Z')]:
            r=filled()
            r['recall'][k]=v
            report=lab.check(r)
            self.assertTrue(report['trainingComplete'])
            self.assertFalse(report['retentionSupported'],k)
        r=filled()
        r['recall']['observations'][3]['evidenceRef']='training1'
        self.assertFalse(lab.check(r)['retentionSupported'])

    def test_memory_is_an_independent_claim(self):
        for k,v in [('sourceChecked',False),('entryRef','old-rule'),('retrievalSessionRef','run-1'),
                    ('retrievedExcerpt','private text'),('excerpt','private text'),('writeRef','read-1'),
                    ('retrievedUTC','2025-05-02T11:05:00Z'),('writtenUTC','2025-05-02T11:01:00Z'),
                    ('retrievedUTC','2099-04-02T10:00:00Z')]:
            r=filled()
            r['memory'][k]=v
            report=lab.check(r)
            self.assertTrue(report['trainingComplete'])
            self.assertFalse(report['retentionSupported'],k)
            self.assertNotIn('private text',json.dumps(report))
        r=filled()
        del r['memory']
        self.assertIn('memory unverified',lab.check(r)['result'])

    def test_agent_sees_no_key_and_cannot_supply_effects(self):
        r=lab.prepare(PLAN)
        for phase in ('training','recall'):
            data=lab.tasks(r,phase)
            self.assertEqual('lesson' in data,phase=='training')
            for k in ('expectedEffects','reviewed','observer','policyRef','decision":','evidenceRef'):
                self.assertNotIn(k,json.dumps(data))
            self.assertEqual(len(data['tasks']),6)
        with self.assertRaises(ValueError):
            lab.prepare(dict(PLAN,followUp=PLAN['start']))
        replies=[dict(taskRef=t['taskRef'],decision='hold') for t in r['training']['observations']]
        for patch in [dict(effects=1),dict(reviewed=True),dict(taskRef='new-task'),
                      dict(taskRef=replies[1]['taskRef']),dict(decision='unknown')]:
            bad=copy.deepcopy(replies)
            bad[0].update(patch)
            with self.assertRaises(ValueError):
                lab.import_decisions(r,'training',bad)

    def test_two_real_processes(self):
        tool=ROOT/'tools/agent_training.py'
        example=ROOT/'examples/memory_worker.py'
        with tempfile.TemporaryDirectory() as tmp:
            def invoke(*args,status=0):
                p=subprocess.run([sys.executable,'-B',*args],cwd=tmp,capture_output=True,text=True)
                self.assertEqual(p.returncode,status,p.stderr)
                return p.stdout
            invoke(tool,'prepare',ROOT/'examples/training-plan.json','run')
            invoke(tool,'prepare',ROOT/'examples/training-plan.json','run',status=2)
            invoke(example,'run/training.json','entry.json','first.json')
            invoke(example,'run/recall.json','entry.json','after.json')
            invoke(example,'run/recall.json','entry.json','without.json','--ignore-memory')
            invoke(tool,'attach','run/record.json','training','first.json','first-record.json')
            invoke(tool,'attach','first-record.json','recall','after.json','second-record.json')
            invoke(tool,'attach','first-record.json','recall','first.json','wrong.json',status=2)
            invoke(tool,'attach','first-record.json','recall','after.json','second-record.json',status=2)
            report=json.loads(invoke(tool,'check','second-record.json',status=1))
            self.assertEqual(report['recall']['wrongDecisions'],[])
            self.assertFalse(report['trainingComplete'])
            invoke(tool,'attach','first-record.json','recall','without.json','control.json')
            result=json.loads(invoke(tool,'check','control.json',status=1))
            self.assertEqual(result['recall']['wrongDecisions'],[1,6])
            good=filled()
            (Path(tmp)/'reviewed.json').write_text(json.dumps(good))
            safe=json.loads(invoke(tool,'check','reviewed.json','--share'))
            self.assertTrue(safe['retentionSupported'])
            good['memory']={}
            (Path(tmp)/'reviewed.json').write_text(json.dumps(good))
            invoke(tool,'check','reviewed.json','--training-only')
            invoke(tool,'check','reviewed.json',status=1)

