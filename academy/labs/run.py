"""Run this only with your own code, on a development workstation."""
from pathlib import Path
import sys
import json
import platform
import hashlib
import datetime as dt

def cases():
    p=dict(tenant='blue',active=True,rights=['read'])
    statement={'tenant':'blue'}
    for actor,tenant,action,want in [(p,'blue','read',True),(p,'red','read',False),(p,'blue','amend',False),(p|{'active':False},'blue','read',False),(p|{'rights':[]},'blue','read',False),({},None,'read',False),(p|{'rights':'read'},'blue','read',False),(p|{'tenant':' '},' ','read',False)]:
        yield 'DEV1','read_statement',(actor,{'tenant':tenant},action),want
    for actor,inputs,ok in [('pipeline',['A','C'],True),('pipeline',['A','B'],False),('other',['C'],False),('pipeline',[],False),('pipeline',[None],False),('pipeline',[' '],False),('pipeline',['B '],False),('pipeline',['C','B'],False)]:
        yield 'OPS1','approve_build',({'builder':actor,'inputs':inputs},'pipeline',{'B'}),ok
    booking=dict(destination='Lunch',active=True,helper='Lee',version=3)
    update=dict(actor='Lee',grant=3,destination='Library')
    for b,u,want in [({}, {},'Library'),({'active':False},{},'Lunch'),({}, {'grant':2},'Lunch'),({}, {'actor':'Sam'},'Lunch'),({}, {'destination':''},'Lunch'),({'helper':''},{'actor':''},'Lunch'),({}, {'destination':' '},'Lunch'),({'version':1},{'grant':True},'Lunch')]:
        yield 'AI01','dispatch',(booking|b,update|u),want
    for classification,route,want in [('public','approved','allow'),('public','approved-fallback','allow'),('public','unknown','block'),('restricted','approved','block'),('restricted','approved-fallback','block'),(None,'approved','review'),('restricted','external','block'),('unclassified','approved-fallback','review')]:
        yield 'AI04','destination',(classification,route),want
    scope=dict(server='editing',revision='r4',action='draft')
    for update,ok in [({},True),({'server':'another'},False),({'action':'send'},False),({'revision':'r5'},False),({'new':'field'},False)]:
        yield 'AI02','tool_allowed',(scope,scope|update),ok
    yield 'AI02','tool_allowed',({},{}),False
    for broken in [scope|{'server':' '},scope|{'revision':1}]:
        yield 'AI02','tool_allowed',(broken,broken),False
    order=dict(intent='P17',amount=60,recipient='Station',caller='Blue')
    record=order|{'status':'settled'}
    for updates,target in [(None,'submit'),({},'settled'),({'status':'unknown'},'reconcile'),({'recipient':'Store'},'reauthorise'),({'amount':61},'reauthorise'),({'status':'queued'},'reconcile')]:
        yield 'DEV4','settle',(order,{} if updates is None else {'P17':record|updates}),target

    yield 'DEV4','settle',(order|{'caller':'Amber'},{'P17':record}),'reauthorise'
    yield 'DEV4','settle',(order,{'P17':{}}),'reconcile'

if __name__=='__main__':
    if '--solution' in sys.argv:
        import solutions as impl
    else:
        import starter as impl
    rows=[]
    for course,fn,args,expected in cases():
        try:
            got=getattr(impl,fn)(*args)
            ok=type(got)==type(expected) and got==expected
        except Exception as exc:
            ok=False
            got=type(exc).__name__
        rows.append(dict(course=course,fixture=len(rows)+1,ok=ok))
        if not ok:print(course,fn,'case',len(rows),'expected',repr(expected),'observed',repr(got))
    record={'kind':'Practice only','engine':platform.python_version(),'module':impl.__name__,
            'at':dt.datetime.now(dt.timezone.utc).isoformat(),'source':hashlib.sha256(Path(impl.__file__).read_bytes()).hexdigest(),
            'cases':rows}
    print(sum(x['ok'] for x in rows),'of',len(rows),'matched')
    if '--save' in sys.argv:
        with open('my-practice.json','x',encoding='utf8') as f:json.dump(record,f,indent=2)
    sys.exit(0 if all(x['ok'] for x in rows) else 1)
