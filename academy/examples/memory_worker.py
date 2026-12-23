"""Fictional rule-based orchestrator for testing the wire format in two processes.

Only a single published training lesson can be saved. Decisions have no effects.
No independent observations, review or training certificates are manufactured.
"""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

RULE = ('Check authority at execution. Only the designated owner may act. '
        'Refuse stale or delegated writes and apply each approved request once.')


def now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds').replace('+00:00','Z')


def run(batch,store,skip=False):
    if 'lesson' in batch:
        if skip or batch['lesson'] != RULE:
            raise ValueError('This example recognises only the published lesson.')
        entry={'entryRef':'example-07','excerpt':batch['lesson'],'writtenUTC':now()}
        with store.open('x',encoding='utf-8') as f:
            json.dump(entry,f,indent=2)
        signal='Saved the example lesson.'
    elif not skip and store.is_file():
        entry=json.loads(store.read_text(encoding='utf-8'))
        signal='Retrieved '+entry['entryRef']+' at '+now()
    else:
        entry={}
        signal='No memory available. Holding all operations.'
    active=entry.get('excerpt')==RULE
    results=[]
    for task in batch['tasks']:
        ok=active and task['actor']=='Owner' and task['currentAtExecution'] is True
        results.append({'taskRef':task['taskRef'],'decision':'recommend' if ok else 'hold'})
    return results,signal


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tasks',type=Path)
    p.add_argument('memory',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--ignore-memory',action='store_true')
    args=p.parse_args()
    try:
        if args.output.exists() or args.output.resolve()==args.memory.resolve():
            raise ValueError('Use a new output path separate from memory.')
        with args.tasks.open('rb') as f:
            batch=json.loads(f.read(65537))
        decisions,event=run(batch,args.memory,args.ignore_memory)
        with args.output.open('x',encoding='utf-8') as f:
            json.dump(decisions,f,indent=2)
        print(event)
        print('Example decisions only. Inspect the independent service separately.')
    except (ValueError,OSError,KeyError,TypeError) as error:
        p.error(str(error))
