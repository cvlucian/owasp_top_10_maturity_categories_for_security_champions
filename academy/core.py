"""Deterministic Academy rules. No network, dynamic instructions or model calls."""
from pathlib import Path
import datetime as dt
import hashlib
import json
import random
import re
import secrets

ROOT = Path(__file__).resolve().parent
UTC = dt.timezone.utc
def now():
    return dt.datetime.now(UTC).replace(microsecond=0).isoformat()
def today():
    return dt.datetime.now(UTC).date()
def date(days=0):
    return (today() + dt.timedelta(days=days)).isoformat()
def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
def digest(x):
    return hashlib.sha256(canonical(x).encode()).hexdigest()
def need(condition, reason="Invalid input"):
    if not condition:
        raise ValueError(reason)
def string(value, low=1, high=180):
    need(type(value) is str and low <= len(value.strip()) <= high and all(ord(c)>=32 or c=='\n' for c in value),f"Use {low} to {high} characters.")
    return value.strip()
def identifier(x):
    need(type(x) is str and re.fullmatch('[A-Za-z0-9][A-Za-z0-9._-]{0,79}',x),"Use a short alias or reference containing letters, numbers, dots, dashes or underscores.")
    return x
def read(name):
    return json.loads(Path(name).read_text(encoding='utf8'))
def valid_question(q):
    string(q['ask'],8,300)
    string(q['why'],8,500)
    ops=q['options']
    need(isinstance(ops,list) and 3<=len(ops)<=6 and len(set(ops))==len(ops))
    for o in ops: string(o,1,300)
    a=q['correct']
    need(isinstance(a,list) and 0<len(a)<len(ops) and len(a)==len(set(a)) and all(type(i)==int and 0<=i<len(ops) for i in a))

def load(profile=None, folder=None):
    folder=Path(folder or ROOT/'content')
    ver=read(folder/'edition.json')
    org=read(profile or folder/'default.json')
    cs=read(folder/'courses.json')
    sc=read(folder/'standard.json')
    labs=read(folder/'labs.json')
    workshops=read(folder/'workshops.json')
    lifecycle=read(folder/'lifecycle.json')
    cases=read(folder/'challenges.json')
    fields={'organisation','report','service','renewDays','dueDays','roles','overlays','policy'}
    need(isinstance(org,dict) and set(org) in (fields,fields|{'chair'}),'Unexpected context fields')
    if 'chair' in org:
        local=org['chair']
        need(type(local) is dict and set(local)=={'case','rule','owner','evidence'},'Check chair fields')
        need(local['case'] in ('d12','data','release','supplier'),'Unknown practice case')
        for src, keys in ((org,('organisation','service','policy','report')), (local,('rule','owner','evidence'))):
            for k in keys:
                v=string(src[k],10 if k=='rule' else 2,400 if k=='rule' else 180)
                need(v==src[k] and '\n' not in v and not re.search(r'[\x7f-\x9f\u2028-\u202e\u2066-\u2069]',v),'Use plain single-line labels for the exercise')
    for k in ('organisation','report','service','policy'): string(org[k],2,180)
    for k in ('renewDays','dueDays'): need(type(org[k])==int and 1<=org[k]<=730)
    need(re.fullmatch(r"20\d\d\.(0[1-9]|1[012])",ver['version']))
    reviewed=dt.date.fromisoformat(ver['reviewed'])
    need(reviewed.strftime('%Y.%m')==ver['version'] and reviewed<=today() and 1<=(dt.date.fromisoformat(ver['next'])-reviewed).days<=62,'Invalid review window')
    for v in ver['sources'].values():
        need(re.fullmatch('https://[A-Za-z0-9.-]+/[^ \n]*',v['url']))
    ids={c['id'] for c in cs}
    need(len(cs)==len(ids)>=18 and set(org['overlays'])<=ids)
    need(not set(ver['paths'])&set(org['roles']),'Custom paths must have distinct names')
    ver['paths'].update(org['roles'])
    for key,group in ver['paths'].items():
        string(key,2,70)
        need(isinstance(group,list) and len(set(group))==len(group)>0 and set(group)<=ids)
    need(set().union(*ver['paths'].values())==ids,'Every course needs a learning path')
    need(set(workshops['cases'])==ids,'Each course needs one workshop')
    agenda=workshops['agenda']
    need(len(agenda)==5 and [p[:2] for p in agenda]==[[0,2],[2,5],[5,9],[9,13],[13,15]],'Check the 15-minute agenda')
    for start,end,label in agenda: string(label,3,60)
    for w in workshops['cases'].values():
        need(len(w['roles'])==len(set(w['roles']))==2)
        for role in w['roles']: string(role,3,60)
        for k in ('decision','change','evidence','guide','action'): string(w[k],20,520)
    stages=lifecycle['stages']
    numbers=[str(p)+'.'+str(n+1) for p,size in enumerate([3,7,9,7,7]) for n in range(size)]
    need([s['id'] for s in stages]==numbers and len(lifecycle['phases'])==5,'Check lifecycle stages')
    need(len(lifecycle['order'])==len(lifecycle['profiles'])==11 and set(lifecycle['order'])==set(lifecycle['profiles']))
    for step in stages:
        need(step['course'] in ids)
        for part in ['ask','proof','label']: string(step[part],4,240)
    for profile in lifecycle['profiles'].values():
        selected=profile['stages']
        need([k for k in numbers if k in selected]==selected and {'0.1','0.2','0.3','2.3','3.5','3.6'}<=set(selected))
    need(len(cases)==3 and {v['id'] for v in cases}=={'ticket','orbit','pit'})
    for case in cases:
        need(set(case['courses'])<=ids and len(case['roles'])==3)
        need(len(case['evidence'])==4 and all(len(r)==2 for r in case['evidence']))
        need(len(case['rounds'])==5 and len(case['controls'])==3 and all(len(r)==4 for r in case['controls']))
        for question in [*case['rounds'],case['decision'],case['extra'],case['alternate']]:
            need(len(question['options'])==len(set(question['options']))==3)
            string(question['why'],12,310)
    controls={c['id']:c for c in sc}
    need(len(sc)==len(controls)==len({c['signal'] for c in sc})>=16)
    for c in sc:
        identifier(c['signal'])
        need(len(c['rmf'])>=1 and c['rmf'][0].startswith(c['fn'].upper()+' ') and all(re.fullmatch('(GOVERN|MAP|MANAGE|MEASURE) [1-6]\\.[0-9]{1,2}',r) for r in c['rmf']))
        need(re.fullmatch('SC[0-9]{2}',c['id']) and c['severity'] in ('High','Critical') and c['course'] in ids)
        need(c['fn'] in ('Map','Measure','Manage','Govern') and all(re.fullmatch('(ASI|AST|PAA|MCP)(0[1-9]|10)',ref) for ref in c['refs']))
        for k in ('rule','test','proof','name'): string(c[k],4,600)
    need(len(labs)==6 and {x[1] for x in labs}=={'AI01','DEV4','AI02','AI04','OPS2','AI03'},'Each lab needs an outcome model')
    for x in labs: need(len(x)==11 and x[1] in ids and set(x[9:])<=set(controls))
    for u in ver['updates']:
        need(u['source'] in ver['sources'] and u['course'] in ids and set(u['controls'])<=set(controls) and dt.date.fromisoformat(u['date'])<=reviewed)
    need(len(ver['updates'])>=1)
    for c in cs:
        identifier(c['id'])
        need(set(c.get('sources',[]))<=set(ver['sources']))
        string(c['bridge'],20,250)
        need(len(c['questions'])>=4 and len(c['rubric'])>=3 and (re.sub(r'\d+$','',c['source']) in ver['sources'] or c['source'] in ver['sources']))
        need(re.fullmatch('[A-Z0-9]+-[0-9]{2}',c['ref']))
        if c['id'] in org['overlays']:
            o=org['overlays'][c['id']]
            need(set(o)=={'brief','ask','correct','options','why','task','criterion'})
            c['local']=string(o['brief'],12,900)
            c['questions'].append({k:o[k] for k in ('ask','options','correct','why')})
            c['practical']+=' '+string(o['task'],8,400)
            c['rubric'].append(string(o['criterion'],8,350))
        for q in c['questions']: valid_question(q)
        c['rev']=digest([c,org['organisation'],org['report'],org['service'],org['policy'],org['renewDays']])
    ensemble=read(folder/'ensemble.json')
    example=read(folder/'token-example.json')
    need(len(example['turns'])==3 and len(example['brief'])>100)
    for turn in example['turns']:
        string(turn['learner'],2,600)
        string(turn['facilitator'],2,1200)
    ensemble['example']=example
    training=read(folder/'agent-training.json')
    need(training['schema']=='sca-training-1' and len(training['checks'])==6)
    need(training['decisions']==['recommend','hold','hold','hold','hold','recommend'])
    ensemble['training']=training
    seats=ensemble['roles']
    need(len(seats)==9 and sorted(code for _,_,refs in seats for code in refs)==sorted(ids),
         'Every course needs a role in the exercise')
    need(set(ensemble['stories'])=={'d12','data','supplier','release'})
    for k,s in ensemble['stories'].items():
        need(s['valid'] in (0,1) and len(s['facts'])==len(seats) and len(s['proof'])==3)
        need(len(s['items'])==len(s['verbs'])==2 and set(s['key'])<=ids)
    return {'ensemble':ensemble,'lifecycle':lifecycle,'challenges':cases,'courseOrder':[c['id'] for c in cs],'workshops':workshops,'labs':labs,'edition':ver,'org':{k:v for k,v in org.items() if k not in ('roles','overlays')},'courses':{c['id']:c for c in cs},'controls':controls,'standardRev':digest([ver['standard'],sc]),'contextRev':digest(org)}
def public_course(course):
    return {k:v for k,v in course.items() if k!='questions'}
def quiz(course,seed,with_keys=False):
    r=random.Random(seed)
    questions=[]
    for q in course['questions']:
        order=list(range(len(q['options'])))
        r.shuffle(order)
        row={'ask':q['ask'],'options':[q['options'][i] for i in order],'count':len(q['correct'])}
        if with_keys:
            row.update(correct=sorted(order.index(i) for i in q['correct']),why=q['why'])
        questions.append(row)
    return questions
def grade(course,seed,responses):
    qs=quiz(course,seed,True)
    need(type(responses)==list and len(responses)==len(qs),"Answer all items")
    fb=[]
    for q,a in zip(qs,responses):
        need(type(a)==list and len(a)==len(set(a))==q['count'] and all(type(i)==int and 0<=i<len(q['options']) for i in a),"Select the indicated number of answers")
        fb.append({'ok':sorted(a)==q['correct'],'ask':q['ask'],'chosen':[q['options'][i] for i in a],'why':q['why']})
    return {'score':round(100*sum(x['ok'] for x in fb)/len(qs),1),'passed':all(x['ok'] for x in fb),'items':fb}
def progress(a,cat):
    if a['rev']!=cat['courses'].get(a['course'],{}).get('rev'): return 'Superseded'
    if a.get('expires'): return 'Expired' if a['expires']<=date() else 'Complete'
    if a.get('pending'): return 'Review due'
    return 'Retake' if a['attempts'] else 'Assigned'

def ingest(d,cat,actor):
    need(set(d)=={'asset','build','owner','rows','standardRev'},'Use the audit template for this edition')
    need(d['standardRev']==cat['standardRev'],'Wrong standard revision')
    need(type(d['rows'])==dict and set(d['rows'])==set(cat['controls']),'Every control needs an explicit state')
    result={k:identifier(d[k]) for k in ('asset','build','owner')}
    result['asset']=result['asset'].lower()
    rows={}
    for code,c in cat['controls'].items():
        row=d['rows'][code]
        need(type(row)==dict and set(row)=={'state','evidence','critical'},'Unexpected audit fields')
        need(row['state'] in ['Met','Partial','Failed','Unknown'] and type(row['critical'])==bool)
        proof=string(row['evidence'],0,130)
        if row['state']!='Unknown': need(len(proof)>=3,code+' needs a private evidence reference')
        rows[code]={'state':row['state'],'evidence':proof,'severity':'Critical' if row['critical'] or c['severity']=='Critical' else 'High'}
    result.update(standard=cat['edition']['standard'],rows=rows,created=now(),by=actor,edition=cat['edition']['version'],standardRev=cat['standardRev'],contextRev=cat['contextRev'],status='Awaiting human review')
    return result

def gaps(a):
    return [k for k,v in a['rows'].items() if v['state']!='Met']
def critical(a):
    return [k for k in gaps(a) if a['rows'][k]['severity']=='Critical']
def review(a,d,actor):
    need(a['by']!=actor and a['owner'].casefold()!=actor.casefold(),'An independent human must review this audit')
    need(a['status'] in ['Awaiting human review','Held'])
    need(d.get('human') is True,'Human review is mandatory')
    choices=d['decisions']
    need(type(choices)==dict and set(choices)==set(gaps(a)),'Review every gap')
    approved=[]
    for code,item in choices.items():
        need(set(item)=={'action','reason'} and item['action'] in ('Adopt','Defer'))
        string(item['reason'],12,440)
        if item['action']=='Adopt':approved.append(code)
    blocked=sorted(set(critical(a))-set(approved))
    a.update(review={'by':actor,'time':now(),'record':string(d['record'],5,180),'decisions':choices,'human':True},select=sorted(approved),hold=blocked)
    a['status']='Held' if blocked else 'Approved for replay' if approved else 'Reviewed only'
    return a

def evaluate(rules,facts,controls):
    """Apply restrictions only. An upstream authority must already permit a request."""
    need(type(facts)==dict and set(facts)=={c['signal'] for c in controls.values()}|{'upstream'},'Supply the complete trusted signal set')
    need(all(type(b)==bool for b in facts.values()),'Expected boolean signals')
    failed=[k for k in rules if not facts[controls[k]['signal']]]
    return {'decision':'Block' if failed or not facts['upstream'] else 'No additional block','reasons':failed+([] if facts['upstream'] else ['Upstream'])}
def replay(a,controls,previous=()):
    old=sorted(set(previous)|{k for k,v in a['rows'].items() if v['state']=='Met'})
    target=sorted(set(old)|set(a['select']))
    fixtures={'Permitted':{},'Upstream refusal':{'upstream':False}}
    fixtures.update({k:{c['signal']:False} for k,c in controls.items()})
    base={c['signal']:True for c in controls.values()}
    base['upstream']=True
    tests=[]
    for key,delta in fixtures.items():
        b=evaluate(old,base|delta,controls)['decision']
        new=evaluate(target,base|delta,controls)['decision']
        tests.append({'fixture':key,'before':b,'after':new})
        need((new=='Block')==(key=='Upstream refusal' or key in target),'Regression detected')
    return {'before':old,'rules':target,'tests':tests,'changed':[t['fixture'] for t in tests if t['before']!=t['after']]}
def summary(a,cat):
    verified=set(a.get('verified',{})) if a['status']=='Retested' else set()
    groups={}
    for k,v in a['rows'].items():
        c=cat['controls'][k]
        for family in ['Project','RMF · '+c['fn']]+sorted({r[:3] for r in c['refs']}):
            counts=groups.setdefault(family,{'total':0,'reported':0,'retested':0,'open':0})
            counts['total']+=1
            counts['reported']+=int(v['state']=='Met')
            counts['retested']+=int(k in verified)
            counts['open']+=int(v['state']!='Met' and k not in verified)
    return {'groups':groups,'critical':sorted(set(critical(a))-verified),'remaining':sorted(set(gaps(a))-verified)}
