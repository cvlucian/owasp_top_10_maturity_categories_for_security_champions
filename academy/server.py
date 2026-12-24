"""Security Champions Academy. One private organisation per deployment."""
import argparse, os, sqlite3, hmac
from contextlib import closing
from wsgiref.simple_server import make_server
from core import (ROOT,canonical,digest,identifier,date,now,need,string,secrets,load,
                  quiz,grade,public_course,progress,ingest,review,critical,gaps,replay,
                  summary,evaluate,read,json,dt)

ROLES=('learner','manager','auditor','reviewer','operator','verifier','gateway')
STATUSES=('Requested','Matched','Scheduled','Delivered','Closed')
def connect(path):
    con=sqlite3.connect(path,timeout=8)
    con.row_factory=sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON')
    con.execute('PRAGMA synchronous=FULL')
    return con
def init(path):
    with closing(connect(path)) as con,con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users (name TEXT PRIMARY KEY COLLATE NOCASE, role TEXT NOT NULL, credential TEXT UNIQUE, active INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS records (ref TEXT PRIMARY KEY, kind TEXT, body TEXT);
        CREATE TABLE IF NOT EXISTS history (seq INTEGER PRIMARY KEY, stamp TEXT, actor TEXT, role TEXT, event TEXT, ref TEXT, body TEXT, prior TEXT, checksum TEXT);
        CREATE TRIGGER IF NOT EXISTS protect_update BEFORE UPDATE ON history BEGIN SELECT RAISE(ABORT,'Append only'); END;
        CREATE TRIGGER IF NOT EXISTS protect_delete BEFORE DELETE ON history BEGIN SELECT RAISE(ABORT,'Append only'); END;
        """)
def journal(con,actor,role,event,ref,value):
    prev=con.execute('SELECT checksum FROM history ORDER BY seq DESC LIMIT 1').fetchone()
    row=[now(),actor,role,event,ref,canonical(value),prev[0] if prev else 'start']
    con.execute("INSERT INTO history(stamp,actor,role,event,ref,body,prior,checksum) VALUES(?,?,?,?,?,?,?,?)",row+[digest(row)])
def history(con):
    prev='start'
    rows=[]
    for row in con.execute("SELECT * FROM history ORDER BY seq"):
        need(prev==row['prior'] and digest(list(row)[1:-1])==row['checksum'],'Log verification failed')
        prev=row['checksum']
        rows.append(dict(row)|{'body':json.loads(row['body'])})
    return rows
def provision(db,name,role,disable=False):
    name=identifier(name).lower()
    need(role in ROLES)
    key=secrets.token_urlsafe(32)
    with closing(connect(db)) as con,con:
        con.execute('BEGIN IMMEDIATE')
        old=con.execute('SELECT * FROM users WHERE name=?',(name,)).fetchone()
        if old: need(old['role']==role,'Use a new subject for a different role')
        con.execute('INSERT OR REPLACE INTO users VALUES(?,?,?,?)',(name,role,digest(key),int(not disable)))
        journal(con,'console','admin','disabled' if disable else 'provision',name,{'role':role})
    return key if not disable else 'Disabled'
def allrows(con,kind):
    return [json.loads(r[0]) for r in con.execute('SELECT body FROM records WHERE kind=? ORDER BY rowid DESC',(kind,))]
def get(con,kind,ref):
    row=con.execute('SELECT body FROM records WHERE kind=? AND ref=?',(kind,identifier(ref))).fetchone()
    need(row is not None,'Unknown record')
    return json.loads(row[0])
def newref():
    return secrets.token_hex(8)
def put(con,kind,obj,actor,role,action):
    ref=obj.setdefault('id',newref())
    con.execute("INSERT INTO records VALUES(?,?,?) ON CONFLICT(ref) DO UPDATE SET body=excluded.body WHERE kind=excluded.kind",(ref,kind,canonical(obj)))
    journal(con,actor,role,action,ref,{k:v for k,v in obj.items() if k!='seed'})
    return ref
def audit_view(a,cat):
    current=a['standardRev']==cat['standardRev'] and a['contextRev']==cat['contextRev']
    return a|{'current':current,'summary':summary(a,cat) if current else {'groups':{},'remaining':gaps(a),'critical':critical(a)}}
def safe_user(a,cat):
    row={k:v for k,v in a.items() if k!='seed'}
    row['state']=progress(a,cat)
    row['overdue']=row['state'] not in ('Complete','Superseded') and a['due']<date()
    if row['state']=='Expired': row['overdue']=True
    return row
def active(db,asset):
    return [a for a in allrows(db,'audit') if a['asset']==asset and a['status'] in ('Applied in lab','Retested')]
def todo(db,asset,cat):
    # The newest record governs. An older unresolved observation can be
    # superseded only by an explicit independent recovery retest.
    recent=next((a for a in allrows(db,'audit') if a['asset']==asset),None)
    if not recent or recent['status']!='Retested':return ['Awaiting current retest']
    return audit_view(recent,cat)['summary']['remaining']
def carry(db,a):
    older=next((x for x in allrows(db,'audit') if x['asset']==a['asset']),None)
    if not older:return
    a['predecessor']=older['id']
    open_ids=set(gaps(older))|set(older.get('disputed',[]))
    if older['status']=='Retested':open_ids-=set(older['verified'])
    if older['status']=='Rolled back':open_ids.update(older['select'])
    need(open_ids<=set(a['rows']), 'An earlier control needs a human-led migration')
    for k in sorted(open_ids):
        row=a['rows'][k]
        if row['state']=='Met':row['state']='Partial'
        if older['rows'][k]['severity']=='Critical' or older['status']=='Rolled back' or k in older.get('disputed',[]):
            row['severity']='Critical'
    a['carried']=sorted(open_ids)

def ranks(r):
    days=max(0,(dt.date.fromisoformat(date())-dt.date.fromisoformat(r['created'][:10])).days)
    return (r['stage'] in ('Delivered','Closed'), -({'Zero':4,'Limited':2,'Available':0}[r['budget']]+min(days//7,9999)),r['created'])
def actions(db,cat,actor,role,op,d):
    def allow(*roles):
        if role not in roles:raise PermissionError
    def learner(ref):
        obj=get(db,'assignment',ref)
        need(obj['learner']==actor,'Assignment belongs to another learner')
        return obj
    def fresh():
        need(date()<=cat['edition']['next'],'Monthly review window elapsed. Refresh the approved edition.')
    def group(name):
        return [x['name'] for x in db.execute('SELECT name FROM users WHERE role=? AND active=1 ORDER BY name',(name,))]
    def stored(kind,x):
        return {'id':put(db,kind,x,actor,role,op)}
    def assemble(a):
        a['statusTime']=now()
        return stored('audit',a)
    def tasks():
        return [safe_user(x,cat) for x in allrows(db,'assignment') if role in ('manager','reviewer') or actor==x['learner']]
    def audits():
        return [audit_view(a,cat) for a in allrows(db,'audit')]
    ed=cat['edition']
    if op=='state':
        allow(*ROLES[:-1])
        cs={k:public_course(c) for k,c in cat['courses'].items()}
        if role=='learner':
            for a in tasks():
                if a['state'] in ('Assigned','Retake'):
                    cs[a['course']]['questions']=quiz(cat['courses'][a['course']],learner(a['id'])['seed'])
        requests=[r for r in allrows(db,'need') if role=='manager' or actor==r['by']]
        return cat|{'courses':cs,'role':role,'actor':actor,'tasks':tasks(),'needs':sorted(requests,key=ranks),
                    'audits':audits() if role in ('reviewer','auditor','operator','verifier') else [],
                    'learners':group('learner') if role=='manager' else [],'today':date()}
    if op=='request':
        allow(*ROLES[:-1])
        need(d['budget'] in ('Zero','Limited','Available') and d['format'] in ('Offline','Workshop','Mentor','Accessible text','Sponsored practice'))
        r={'by':actor,'topic':string(d['topic'],3,120),'budget':d['budget'],'format':d['format'],'language':string(d['language'],2,48),
           'outcome':string(d['outcome'],8,300),'created':now(),'stage':'Requested','updates':[]}
        need(not any(z['by']==actor and z['topic'].casefold()==r['topic'].casefold() and z['stage'] not in ('Delivered','Closed') for z in allrows(db,'need')),'You already have an open request on this topic')
        return stored('need',r)
    if op=='match':
        allow('manager')
        r=get(db,'need',d['id'])
        stage=d['stage']
        need(r['stage'] not in ('Delivered','Closed') and (stage=='Closed' or STATUSES.index(stage)==STATUSES.index(r['stage'])+1),'Move one stage at a time')
        r['updates'].append({'stage':stage,'by':actor,'at':now(),'plan':string(d['plan'],8,250),'owner':identifier(d['owner'])})
        r['stage']=stage
        return stored('need',r)
    if op=='assign':
        allow('manager')
        fresh()
        ids=d['courses']
        names=d['learners']
        need(type(ids)==list and ids and set(ids)<=set(cat['courses']) and len(ids)==len(set(ids)))
        need(type(names)==list and names and set(names)<=set(group('learner')) and len(names)==len(set(names)) and len(names)*len(ids)<=2000)
        due=dt.date.fromisoformat(d['due'])
        need(due>=dt.date.fromisoformat(date()),'Choose a current or future due date')
        count=0
        existing=tasks()
        for n in names:
            for code in ids:
                prior=next((x for x in existing if x['learner']==n and x['course']==code and x['state']!='Superseded'),None)
                if prior and prior['state']!='Expired':
                    early=d.get('renew') is True and prior['state']=='Complete' and prior['expires']<=date(cat['org']['dueDays'])
                    if not early:continue
                c=cat['courses'][code]
                stored('assignment',{'renews':prior['id'] if prior else None,'learner':n,'by':actor,'created':now(),'due':due.isoformat(),'course':code,'title':c['title'],'rev':c['rev'],'edition':ed['version'],
                    'context':cat['contextRev'],'policy':cat['org']['policy'],'seed':newref(),'attempts':[],'pending':False})
                count+=1
        return {'assigned':count}
    if op=='submit':
        allow('learner')
        fresh()
        a=learner(d['id'])
        need(progress(a,cat) in ('Assigned','Retake') and d['rev']==a['rev'] and len(a['attempts'])==d['turn'],'Refresh this assignment')
        need(d['ack'] is True,'Acknowledge the current policy')
        course=cat['courses'][a['course']]
        result=grade(course,a['seed'],d['answers'])
        result.update(at=now(),work=string(d['work'],25,900),proof=identifier(d['proof']),ack=True)
        a['attempts'].append(result)
        a.update(pending=result['passed'],seed=newref())
        stored('assignment',a)
        return result
    if op=='mark':
        allow('reviewer')
        fresh()
        a=get(db,'assignment',d['id'])
        need(progress(a,cat)=='Review due' and actor!=a['learner'] and d['turn']==len(a['attempts']),'Review no longer pending')
        ok=d['approve']
        crit=cat['courses'][a['course']]['rubric']
        need(type(ok)==bool and d['human'] is True and type(d['rubric'])==list and len(crit)==len(d['rubric']) and all(type(v)==bool for v in d['rubric']))
        need(not ok or all(d['rubric']),'Every criterion must be observed')
        a['attempts'][-1]['review']={'by':actor,'at':now(),'approve':ok,'criteria':dict(zip(crit,d['rubric'])),'note':string(d['note'],10,500),'human':True}
        a['pending']=False
        if ok:
            a.update(completed=now(),expires=date(cat['org']['renewDays']),receipt=newref(),reviewer=actor)
        return stored('assignment',a)
    if op=='audit':
        allow('auditor')
        if os.environ.get('SC_PROXY_SECRET'):
            need(not str(d.get('asset','')).lower().startswith('minibus-demo') and not any(str(x.get('evidence','')).upper().startswith('DEMO-') for x in d['rows'].values()),'Use the offline or pilot edition for demonstration records')
        a=ingest(d,cat,actor)
        need(not any(z['asset']==a['asset'] and z['status'] in ('Awaiting human review','Held','Approved for replay','Applied in lab') and z['standardRev']==a['standardRev'] and z['contextRev']==a['contextRev'] for z in allrows(db,'audit')),'Finish the current audit for this asset first')
        carry(db,a)
        return assemble(a)
    if op=='returnAudit':
        allow('reviewer')
        a=get(db,'audit',d['id'])
        need(a['status'] in ('Awaiting human review','Held','Approved for replay') and a['by']!=actor and a['owner'].lower()!=actor and d['human'] is True)
        need(next(x for x in allrows(db,'audit') if x['asset']==a['asset'])['id']==a['id'])
        need(type(d['disputed'])==list and d['disputed'] and set(d['disputed'])<=set(a['rows']))
        a.update(status='Returned for correction',disputed=sorted(set(d['disputed'])),
            correction={'human':True,'by':actor,'at':now(),'reason':string(d['reason'],12,450)})
        return assemble(a)
    if op in ('review','apply','verify','rollback'):
        a=get(db,'audit',d['id'])
        if op!='rollback':
            need(next(x for x in allrows(db,'audit') if x['asset']==a['asset'])['id']==a['id'],'Use the latest assessment')
            fresh()
            need(audit_view(a,cat)['current'],'Refresh the audit against the new standard or context')
        if op=='review':
            allow('reviewer')
            review(a,d,actor)
            if a['status']=='Approved for replay':
                prev=active(db,a['asset'])
                a['previous']=prev[0]['id'] if prev else ''
                a['replay']=replay(a,cat['controls'],set(prev[0]['replay']['rules'])&set(cat['controls']) if prev else [])
                a['policyRev']=digest([a['asset'],a['build'],a['standardRev'],a['contextRev'],a['id'],a['review'],a['replay']])
        if op=='apply':
            allow('operator')
            need(actor!=a['owner'].lower(),'Use an independent operator')
            need(a['status']=='Approved for replay' and not a['hold'] and a['review']['human'] and d['policyRev']==a['policyRev'],'Reviewed candidate required')
            prev=active(db,a['asset'])
            need(a['previous']==(prev[0]['id'] if prev else ''),'Prior policy changed. Re-review required.')
            need(a['replay']==replay(a,cat['controls'],set(prev[0]['replay']['rules'])&set(cat['controls']) if prev else []))
            a.update(status='Applied in lab',operator=actor,applied=now(),change=identifier(d['change']))
        if op=='verify':
            allow('verifier')
            need(a['status']=='Applied in lab' and actor not in (a['owner'].lower(),a['operator'],a['by'],a['review']['by']) and d['human'] is True and d['policyRev']==a['policyRev'],'Independent human retest required')
            need(set(d['results'])==set(a['select']) and d['build']==a['build'],'Retest all selected rules on the same build')
            success=True
            for k,result in d['results'].items():
                need(set(result)=={'positive','negative','ok'} and type(result['ok'])==bool)
                need(identifier(result['positive'])!=identifier(result['negative']),'Use distinct references for permitted and refused outcomes')
                success &= result['ok']
            rec={'by':actor,'time':now(),'results':d['results'],'human':True,'record':string(d['record'],10,400)}
            a.setdefault('retests',[]).append(rec)
            if success:
                a.update(verified=d['results'],status='Retested')
                a['attestation']={'scope':'Human attestation for named build and local governance policy only',
                    'verifier':actor,'time':rec['time'],'reviewer':a['review']['by'],'operator':a['operator'],
                    'policyRev':a['policyRev'],'build':a['build'],'agent':a['asset'],'retest':d['results'],
                    'changedInSimulation':a['replay']['changed'],'remaining':summary(a,cat)['remaining']}
            else:
                a.update(status='Rolled back',rollback={'at':now(),'by':actor,'reason':'Failed independent retest'})
        if op=='rollback':
            allow('operator')
            rows=active(db,a['asset'])
            need(rows and rows[0]['id']==a['id'] and next(x for x in allrows(db,'audit') if x['asset']==a['asset'])['id']==a['id'],'Only the latest active policy can be rolled back. Newer assessments hold this asset.')
            if a.get('attestation'):a['attestation']['withdrawnAt']=now()
            a.update(status='Rolled back',rollback={'by':actor,'at':now(),'reason':string(d['reason'],10,400)})
        return assemble(a)
    if op=='rehearse':
        allow('reviewer','operator','verifier')
        a=get(db,'audit',d['id'])
        need(audit_view(a,cat)['current'] and a['status'] in ('Approved for replay','Applied in lab','Retested') and a['policyRev']==d['policyRev'])
        result={phase:evaluate(a['replay'][phase],d['facts'],cat['controls']) for phase in ('before','rules')}
        output={'mode':'Synthetic only','baseline':result['before'],'candidate':result['rules'],'policyRev':a['policyRev'],'fixture':identifier(d['fixture'])}
        journal(db,actor,role,'rehearsal',a['id'],output)
        return output
    if op=='evaluate':
        allow('gateway','operator','verifier')
        asset=identifier(d['asset']).lower()
        aa=active(db,asset)
        if not aa:return {'decision':'Block','reasons':['No active policy']}
        a=aa[0]
        if not audit_view(a,cat)['current'] or d['build']!=a['build'] or a['policyRev']!=d['policyRev'] or date()>ed['next']:
            return {'decision':'Block','reasons':['Stale or unmatched policy']}
        hold=todo(db,asset,cat)
        if hold or a['status']!='Retested' or summary(a,cat)['remaining']:
            return {'decision':'Block','reasons':['Open review, unresolved findings or rollback'],'hold':hold}
        return evaluate(a['replay']['rules'],d['facts'],cat['controls'])|{'policyRev':a['policyRev']}
    if op=='export':
        allow('manager','reviewer','verifier','auditor','operator','learner')
        export={'generated':now(),'by':actor,'contextRev':cat['contextRev'],'standardRev':cat['standardRev'],'edition':ed['version'],'reviewBy':ed['next']}
        if role in ('manager','learner','reviewer'):
            export['assignments']=tasks()
        if role=='manager':
            export.update(population=group('learner'),requests=allrows(db,'need'))
        if role in ('auditor','reviewer','operator','verifier'):export.update(audits=audits())
        rows=history(db)
        export['ledger']={'entries':len(rows),'head':rows[-1]['checksum'] if rows else 'start'}
        journal(db,actor,role,'export','scope',{'head':export['ledger']['head']})
        return export
    raise ValueError('Unknown action')

def application(env,respond):
    headers=[('Content-Type','application/json; charset=utf-8'),('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer'),('X-Frame-Options','DENY'),
             ('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")]
    def done(status,data):
        result=data if isinstance(data,bytes) else canonical(data).encode()
        respond(status,headers+[('Content-Length',str(len(result)))])
        return [result]
    try:
        path=env.get('PATH_INFO')
        # Only public interface assets are accessible from the sign-in screen.
        media = {'/brand/SCA-Header-primary.svg':'image/svg+xml','/brand/SCA-Owl-reverse.svg':'image/svg+xml',
                 '/art/programme.webp':'image/webp', '/art/stage.webp':'image/webp',
                 '/art/DMSans_400Regular.woff2':'font/woff2','/art/DMSans_700Bold.woff2':'font/woff2',
                 '/art/SpaceGrotesk_700Bold.woff2':'font/woff2',
                 '/brand/favicon.svg':'image/svg+xml', '/brand/favicon.ico':'image/x-icon',
                 '/brand/apple-touch-icon.png':'image/png'}
        if path in media and env['REQUEST_METHOD']=='GET':
            headers[0]=('Content-Type',media[path])
            return done('200 OK',(ROOT/'web'/path[1:]).read_bytes())
        if path in ('/','/app.js','/app.css','/organisation.js','/stage.js','/training.js','/native.js','/theatre.js') and env['REQUEST_METHOD']=='GET':
            f='index.html' if path=='/' else path[1:]
            headers[0]=('Content-Type',{'html':'text/html','js':'text/javascript','css':'text/css'}[f.split('.')[-1]]+'; charset=utf-8')
            return done('200 OK',(ROOT/'web'/f).read_bytes())
        if path!='/api' or env['REQUEST_METHOD']!='POST':return done('404 Not Found',{'error':'Use the local application.'})
        if env.get('HTTP_SEC_FETCH_SITE','same-origin') not in ('same-origin','none') or env.get('CONTENT_TYPE','').split(';')[0]!='application/json':
            raise PermissionError
        n=int(env.get('CONTENT_LENGTH') or '0')
        need(0<n<=65536,'Expected a small JSON document')
        data=json.loads(env['wsgi.input'].read(n))
        need(type(data)==dict and type(data.get('data',{}))==dict)
        db=os.environ.get('SC_DB','academy.sqlite3')
        cat=load(os.environ.get('SC_PROFILE'))
        with closing(connect(db)) as con,con:
            con.execute('BEGIN IMMEDIATE')
            if os.environ.get('SC_PROXY_SECRET'):
                expected=os.environ['SC_PROXY_SECRET']
                if len(expected)<32 or not hmac.compare_digest(expected,env.get('HTTP_X_SC_PROXY','')) or env.get('HTTP_X_SC_USER','').strip()=='' or env.get('HTTP_ORIGIN')!=os.environ.get('SC_ORIGIN','invalid') or not os.environ.get('SC_ORIGIN','').startswith('https://'):
                    raise PermissionError
                usr=con.execute('SELECT * FROM users WHERE name=? AND active=1',(env['HTTP_X_SC_USER'],)).fetchone()
            else:
                token=env.get('HTTP_AUTHORIZATION','')
                if not token.startswith('Bearer '):raise PermissionError
                usr=con.execute('SELECT * FROM users WHERE credential=? AND active=1',(digest(token[7:]),)).fetchone()
            if not usr:raise PermissionError
            result=actions(con,cat,usr['name'],usr['role'],data['op'],data.get('data',{}))
        return done('200 OK',result)
    except PermissionError:
        return done('403 Forbidden',{'error':'Access denied. Check your identity and role.'})
    except (KeyError,TypeError,AttributeError,IndexError,OverflowError,RecursionError):
        return done('400 Bad Request',{'error':'Invalid fields. Check the current template.'})
    except ValueError as e:
        return done('400 Bad Request',{'error':str(e)[:160]})
    except Exception:
        return done('503 Service Unavailable',{'error':'Service unavailable. Check the installation and storage.'})
def main():
    p=argparse.ArgumentParser()
    p.add_argument('command',choices=['init','user','disable','serve','verify','archive','check'])
    p.add_argument('name',nargs='?')
    p.add_argument('role',nargs='?',choices=ROLES)
    p.add_argument('--port',type=int,default=8765)
    args=p.parse_args()
    if hasattr(os,'umask'):os.umask(0o077)
    db=os.environ.get('SC_DB','academy.sqlite3')
    cat=load(os.environ.get('SC_PROFILE'))
    if args.command=='check':
        print(cat['org']['organisation'],cat['contextRev'],cat['edition']['version'],cat['standardRev'])
        return
    if args.command=='init':
        init(db)
        print("Database initialised. Use server.py user ALIAS ROLE to provision an individual identity.")
    elif args.command in ('user','disable'):
        print(provision(db,args.name,args.role,args.command=='disable'))
    elif args.command=='serve':
        with make_server('127.0.0.1',args.port,application) as s:
            print('Local pilot at http://127.0.0.1:'+str(args.port),flush=True)
            s.serve_forever()
    else:
        with closing(connect(db)) as con:
            log=history(con)
            if args.command=='archive':
                print(canonical({'events':log,'exported':now()}))
            else:print(len(log),'events. Latest checksum',log[-1]['checksum'] if log else 'start')
if __name__=='__main__':main()
