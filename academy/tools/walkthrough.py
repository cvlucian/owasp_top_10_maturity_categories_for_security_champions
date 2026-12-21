"""Generate an isolated, entirely fictional review pack from the application.
The script exercises human branches as test fixtures. No real approvals or accounts.
"""
from pathlib import Path
import os, tempfile, sys, csv
from contextlib import closing
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server as S
import core as C
from tools.coverage import reconcile
from tools.receiver import demonstration

def walkthrough(out):
    from unittest.mock import patch
    stamp=C.read(C.ROOT/'content/edition.json')['reviewed']
    # This applies only to this disposable fixture. It never touches the live service.
    with patch.object(C,'today',return_value=C.dt.date.fromisoformat(stamp)), \
         patch.object(C,'now',return_value=stamp+'T09:00:00+00:00'), \
         patch.object(S,'now',return_value=stamp+'T09:00:00+00:00'), \
         patch.dict(os.environ,SC_PROXY_SECRET=''):
        simulate(out)

def simulate(out):
    cat=C.load(C.ROOT/'examples/northbank.json')
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as t:
        db=Path(t)/'example.db'
        S.init(db)
        actors={'alex':'learner','morgan':'learner','head':'manager','assessor':'auditor',
                'ruth':'reviewer','oliver':'operator','vivi':'verifier','fixture':'gateway'}
        for alias,role in actors.items():S.provision(db,alias,role)
        with closing(S.connect(db)) as con:
            def api(who,op,**data):
                with con:return S.actions(con,cat,who,actors[who],op,data)
            def store(name,obj):
                (out/(name+'.json')).write_text(C.json.dumps({'notice':'SYNTHETIC FIXTURE. No real person was reviewed.','example':obj},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
            req=api('alex','request',**C.read(C.ROOT/'examples/request.json'))
            api('head','match',**req,plan='Pair with the dispatch mentor in the next free workshop',stage='Matched',owner='Sam')
            api('head','match',**req,plan='Friday at 14.00 in the training depot',stage='Scheduled',owner='Sam')
            api('head','assign',learners=['alex'],courses=['AI01','PEO4'],due=C.date(10))
            api('head','assign',learners=['morgan'],courses=['AI02'],due=C.date(10))
            a=next(r for r in S.allrows(con,'assignment') if r['course']=='AI01')
            for turn in [0,1]:
                q=C.quiz(cat['courses']['AI01'],a['seed'],True)
                answers=[x['correct'] for x in q]
                if turn==0:answers[0]=[(answers[0][0]+1)%len(q[0]['options'])]
                api('alex','submit',id=a['id'],turn=turn,rev=a['rev'],answers=answers,ack=True,
                    work='The duty dispatcher used the approved passenger directory, withdrew the old instruction and checked the driver manifest against the authorised trip.',proof='DEMO-run-'+str(turn))
                a=S.get(con,'assignment',a['id'])
            api('ruth','mark',id=a['id'],turn=2,human=True,approve=True,rubric=[True]*len(cat['courses']['AI01']['rubric']),note='Synthetic witness of original destination and stopped change.')
            api('head','match',**req,plan='Follow-up practical completed and reviewed',stage='Delivered',owner='Sam')
            export=api('head','export')
            store('training',export)
            with open(C.ROOT/'examples/roster.csv',encoding='utf8') as f: store('coverage',reconcile(export,csv.DictReader(f),cat))
            spec=C.read(C.ROOT/'examples/minibus-audit.json')
            spec['standardRev']=cat['standardRev']
            case=api('assessor','audit',**spec)
            choices={k:dict(action='Adopt' if k!='SC13' else 'Defer',reason='Fixture decision after examining '+k) for k in ['SC02','SC12','SC13']}
            api('ruth','review',**case,human=True,decisions=choices,record='DEMO-human-hold')
            held=S.get(con,'audit',case['id'])
            C.need(held['status']=='Held')
            store('held',held)
            choices['SC13']={'action':'Adopt','reason':'Fixture recovery path corroborated by the dispatcher'}
            api('ruth','review',**case,human=True,decisions=choices,record='DEMO-human-decision')
            a=S.get(con,'audit',case['id'])
            ver=a['policyRev']
            facts={c['signal']:True for c in cat['controls'].values()}|{'upstream':True}
            refused=facts|{'mandateLive':False}
            store('policy-comparison',api('oliver','rehearse',**case,policyRev=ver,fixture='withdrawn-consent',facts=refused))
            api('oliver','apply',**case,policyRev=ver,change='DEMO-change')
            test={'asset':a['asset'],'build':a['build'],'policyRev':ver}
            receiver=demonstration(api,case,ver,facts)
            store('receiver-replay',receiver)
            before=api('fixture','evaluate',**test,facts=facts)
            C.need(before['decision']=='Block')
            rows={r['case']:r for r in receiver['observations']}
            lookup={'SC02':'withdrawal','SC12':'retry','SC13':'stop'}
            results={k:dict(ok=rows['permitted']['newMatched'] and rows[lookup[k]]['newMatched'],
                           positive='DEMO-'+C.digest(rows['permitted']), negative='DEMO-'+C.digest(rows[lookup[k]]))
                     for k in a['select']}
            api('vivi','verify',**case,human=True,policyRev=ver,build=a['build'],results=results,record='DEMO: previously redirected, now confirmed in the driver fixture')
            after=api('fixture','evaluate',**test,facts=facts)
            neg=api('fixture','evaluate',**test,facts=refused)
            C.need(neg['decision']=='Block' and after['decision']=='No additional block')
            store('agent-evidence',api('vivi','export'))
            api('oliver','rollback',**case,reason='Synthetic rollback drill')
            recovery=api('fixture','evaluate',**test,facts=facts)
            C.need(recovery['decision']=='Block')
            store('decision-trace',{'beforeVerification':before,'permittedAfterRetest':after,'withdrawnAfterRetest':neg,'afterRollback':recovery})
            store('private-event-history',S.history(con))
    print('Fictional walkthrough passed. Created',len(list(out.glob('*.json'))),'sample records.')
if __name__=='__main__':
    walkthrough(Path(sys.argv[1]) if len(sys.argv)>1 else Path('practice-output'))
