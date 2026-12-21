"""Reconcile a manager JSON export with an independent roster CSV. Print JSON to stdout."""
import argparse,json,csv,sys,datetime as dt
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import load, identifier, need, date, digest, read

def reconcile(obj,roster,cat):
    need(obj['contextRev']==cat['contextRev'],'Use the matching organisational profile and report')
    need(obj['edition']==cat['edition']['version'],'Use the matching edition')
    cut=dt.date.fromisoformat(obj['generated'][:10])
    people={}
    population=set(obj['population'])
    for row in roster:
        name=identifier(row['learner']).lower()
        need(name not in people,'Repeated learner in roster')
        paths=row['paths'].split('+')
        ids=sorted(set(k for path in paths for k in cat['edition']['paths'][path]))
        need(ids and dt.date.fromisoformat(row['due']))
        people[name]=(ids,row['due'])
    need(people,'An empty roster cannot show coverage')
    counts={}
    result=[]
    for name,(ids,due) in people.items():
        for code in ids:
            course=cat['courses'][code]
            records=[x for x in obj['assignments'] if x['learner']==name and x['course']==code and x['rev']==course['rev']]
            active=next((x for x in records if x['state']=='Complete' and cut<dt.date.fromisoformat(x['expires'])),None)
            cycle=records[0] if records else None
            latest=active or cycle
            lapse=any(x.get('expires') and dt.date.fromisoformat(x['expires'])<=cut for x in records) and not active
            if name not in population:status='Identity absent'
            elif latest is None:status='Not assigned'
            elif latest['state']=='Complete':
                last=latest['attempts'][-1]
                ok=last.get('review',{})
                need(ok.get('human') is True and ok.get('approve') is True and ok['by']!=name
                     and set(ok['criteria'])==set(course['rubric']) and all(x is True for x in ok['criteria'].values())
                     and last['passed'] is True and last['score']==100 and last['ack'] is True and latest['receipt'])
                status='Complete' if cut<dt.date.fromisoformat(latest['expires']) else 'Expired'
            else:status=latest['state']
            counts[status]=counts.get(status,0)+1
            result.append({'learner':name,'course':code,'status':status,'due':due,
                'overdue':status!='Complete' and (dt.date.fromisoformat(due)<cut or status=='Expired' or lapse),
                'renewalInProgress':cycle['id'] if cycle and cycle.get('renews') and cycle['state'] in ('Assigned','Retake','Review due') else None,
                'lateCompletion':status=='Complete' and latest['completed'][:10]>due,
                'reference':latest['id'] if latest else None})
    return {'snapshot':obj['generated'],'exportFingerprint':digest(obj),'population':len(people),
            'unmappedActiveAccounts':sorted(population-set(people)),'required':len(result),
            'completed':counts.get('Complete',0),'overdue':sum(r['overdue'] for r in result),
            'counts':counts,'detail':result}
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('export')
    p.add_argument('roster')
    p.add_argument('--profile')
    a=p.parse_args()
    with open(a.roster,encoding='utf-8-sig',newline='') as f: print(json.dumps(reconcile(read(a.export),csv.DictReader(f),load(a.profile)),indent=2))
