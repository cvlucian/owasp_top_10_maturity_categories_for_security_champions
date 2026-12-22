"""Stage and compare a local release. Never fetch, publish, install or apply changes."""
import argparse, json, sys, shutil, datetime as dt, calendar
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import ROOT,load,read,digest,need,date,identifier,string

def begin(out,editor):
    source=ROOT/'content'
    need(not out.exists(),'Choose a new staging directory.')
    prev=read(source/'edition.json')
    now=dt.date.fromisoformat(date())
    ver=now.strftime('%Y.%m')
    need(ver>prev['version'],'The installed edition already covers this month. Use a separate reviewed change for an urgent correction.')
    shutil.copytree(source,out)
    following=(now.replace(day=28)+dt.timedelta(days=5)).replace(day=1)
    end=following.replace(day=calendar.monthrange(following.year,following.month)[1])
    prev.update(version=ver,reviewed=str(now),next=str(end),title='',updates=[])
    (out/'edition.json').write_text(json.dumps(prev,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    rec={'editor':identifier(editor),'reviewer':'','standardReason':'','reassignment':'','tested':'','sourcesChecked':[],'criticalReview':''}
    (out/'review.json').write_text(json.dumps(rec,indent=2)+'\n',encoding='utf8')
def check(stage, preview=False):
    before=load()
    after=load(folder=stage)
    a,b=before['edition'],after['edition']
    need(b['version']>a['version'] and len(b['title'])>=8)
    need(read(stage/'default.json')==read(ROOT/'content/default.json'),'Do not merge company context into shared content')
    record=read(stage/'review.json')
    editor=identifier(record['editor']).casefold()
    if not preview:
        need(editor!=identifier(record['reviewer']).casefold(),'Independent review required')
        string(record['criticalReview'],12,900)
    for key in ('standardReason','reassignment','tested'):string(record[key],12,900)
    need({'RMF','ASI','MCP','PAA','AST','SSDF','EDU'}<=set(record['sourcesChecked'])<=set(b['sources']),'Complete source review')
    for entry in b['updates']:
        need(entry['source'] in record['sourcesChecked'] and entry['status'] and len(entry['lesson'])>30)
    need(set(before['controls'])<=set(after['controls']),'Retiring controls requires an explicit migration')
    need(set(before['courses'])<=set(after['courses']),'Retiring courses requires an explicit migration')
    for key,c in before['controls'].items():
        need(c['signal']==after['controls'][key]['signal'],'Do not reuse old signals')
        need(c['severity']!='Critical' or after['controls'][key]['severity']=='Critical','Cannot silently lower Critical controls')
    changed=[k for k,c in after['controls'].items() if before['controls'].get(k)!=c]
    lessons=[k for k,c in after['courses'].items() if before['courses'].get(k)!=c]
    need(not changed or b['standard']!=a['standard'],'Version changed controls')
    workshops=[k for k,w in after['workshops']['cases'].items() if before['workshops']['cases'].get(k)!=w]
    if before['workshops']['agenda']!=after['workshops']['agenda']:workshops=list(after['workshops']['cases'])
    fieldwork=[k for k in ('lifecycle','challenges') if before[k]!=after[k]]
    need(fieldwork or lessons or changed or workshops or before['labs']!=after['labs'] or any(x['status']=='No material change' for x in b['updates']),'Document reasoned no-change or update work')
    impact=[k for k,c in after['courses'].items() if c['rev']!=before['courses'].get(k,{}).get('rev')]
    return {'candidate':b['version'],'controlsChanged':changed,'reassignChangedCourses':impact,
            'mode':'Human review pending' if preview else 'Review record present. Confirm externally before release',
            'engineeringChanged':fieldwork,'workshopsChanged':workshops,'labsChanged':before['labs']!=after['labs'],'reaudit':before['standardRev']!=after['standardRev'],
            'fingerprint':digest([after,record]),'review':record,'installed':False}
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['begin','preview','check'])
    p.add_argument('stage',type=Path)
    p.add_argument('--editor')
    x=p.parse_args()
    if x.action=='begin':begin(x.stage,x.editor)
    else:print(json.dumps(check(x.stage,x.action=='preview'),indent=2))
