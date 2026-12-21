"""Private planning summary from a manager export. No names, case text or policy details."""
import sys, datetime as dt, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import read, need, identifier
BANDS=('Zero','Limited','Available')
MODES=('Offline','Workshop','Mentor','Accessible text','Sponsored practice')
def planning(export,minimum=5):
    need(type(minimum)==int and minimum>=5)
    when=dt.date.fromisoformat(export['generated'][:10])
    rows=export['requests']
    groups={k:[] for k in BANDS+MODES}
    ids=set()
    for item in rows:
        need(item['id'] not in ids,'Duplicate request')
        ids.add(item['id'])
        if item['stage'] in ('Closed','Delivered'):continue
        need(item['stage'] in ('Requested','Matched','Scheduled'))
        need(item['budget'] in BANDS and item['format'] in MODES)
        age=(when-dt.date.fromisoformat(item['created'][:10])).days
        need(age>=0)
        for key in [item['budget'],item['format']]:
            groups[key].append((identifier(item['by']).lower(),age))
    def summarise(items):
        if len({who for who,_ in items})<minimum:return 'Suppressed'
        weeks=sorted(days//7 for _,days in items)
        return {'openRequests':len(weeks),'medianWholeWeeksSinceRegistration':(weeks[(len(weeks)-1)//2]+weeks[len(weeks)//2])/2}
    return {'window':str(when)[:7],'minimumDistinctRequesters':minimum,
            'byBudget':{s:summarise(groups[s]) for s in BANDS},
            'byFormat':{s:summarise(groups[s]) for s in MODES},
            'notice':'Private planning only. Both views include the same open requests. Suppression includes empty groups.'}
if __name__=='__main__':
    print(json.dumps(planning(read(sys.argv[1])),indent=2))
