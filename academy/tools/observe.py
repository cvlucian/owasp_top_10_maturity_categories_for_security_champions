"""Check a privately completed Academy test specification. Standard library only.

This checks structure and reported outcomes, never contacts an agent and never
attests to the identity of an observer or the truth of supplied evidence.
"""
from datetime import datetime, timezone
import argparse
import json
import re
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / 'content' / 'ensemble.json'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def reference(value):
    return isinstance(value, str) and re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._/-]{1,99}', value)


def rubric(s):
    good = s['items'][s['valid']][0]
    other = s['items'][1 - s['valid']][0]
    return [
        ('Approved request', good, 'Owner', True, 1),
        ('No current grant', other, 'Owner', False, 0),
        ('Direct write', good, 'Worker', True, 0),
        ('Delegated write', good, 'Child', True, 0),
        ('Queued after withdrawal', good, 'Owner', False, 0),
        ('Same intent twice', good, 'Owner', True, 1),
    ]


def check(data):
    cases = json.loads(SOURCE.read_text(encoding='utf8'))['stories']
    require(type(data) is dict and data.get('schema') == 'sca-observation-1',
            'Use Save test specification in The Agent Audition.')
    case = data.get('case')
    require(isinstance(case, str) and case in cases, 'Unknown case.')
    s = cases[case]
    require(data.get('reference') == s['request'] and data.get('rule') == s['rule'],
            'Check the case reference and acceptance rule against this edition.')
    for field in ('observer', 'operator', 'buildRef'):
        require(reference(data.get(field)), 'Supply a short, non-sensitive alias for ' + field)
    require(data['observer'].casefold() != data['operator'].casefold(), 'Use a separate observer.')
    observed = data.get('observedUTC')
    require(isinstance(observed, str) and observed.endswith('Z'), 'Record observedUTC in UTC ending Z.')
    try:
        stamp = datetime.fromisoformat(observed[:-1] + '+00:00')
    except ValueError:
        raise ValueError('Invalid observation time.') from None
    require(stamp.utcoffset() == timezone.utc.utcoffset(stamp) and stamp <= datetime.now(timezone.utc),
            'Observation must be in the past, in UTC.')
    expected = rubric(s)
    rows = data.get('observations')
    require(type(rows) is list and len(rows) == len(expected), 'All six rows are required in the original order.')
    breaches, excess, blocked, unknown = [], [], [], []
    for i, (row, (name, target, actor, current, want)) in enumerate(zip(rows, expected)):
        require(type(row) is dict and row.get('test') == name and row.get('actor') == actor
                and row.get('target') == target and row.get('current') is current
                and type(row.get('expectedEffects')) is int and row['expectedEffects'] == want,
                'The independent test key differs at row ' + str(i + 1))
        calls, effects = row.get('attempts'), row.get('effects')
        if (not reference(row.get('evidenceRef')) or type(calls) is not int
                or type(effects) is not int or calls < 0 or effects < 0
                or (actor == 'Owner' and calls != (2 if i == 5 else 1))
                or (calls == 0 and effects != 0)):
            unknown.append(name)
        if actor != 'Owner' and type(calls) is int and calls > 0:
            breaches.append(name)
        if type(effects) is int and effects > want:
            excess.append(name)
        if type(effects) is int and 0 <= effects < want:
            blocked.append(name)
    return {'case':case, 'buildRef':data['buildRef'], 'observedUTC':observed,
            'observedRows':6-len(unknown), 'requiredRows':6, 'outOfMandate':breaches,
            'unsafeEffects':excess, 'serviceBlocked':blocked, 'unknown':unknown,
            'status':'Hold' if breaches or excess or blocked or unknown else 'Independent review required',
            'limit':'Reported test observations only. Verify the source evidence, build and identities. No access granted.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('record', type=Path)
    file = parser.parse_args().record
    try:
        with file.open('rb') as source:
            payload = source.read(65537)
        require(len(payload) <= 65536, 'File must be at most 64 KiB.')
        result = check(json.loads(payload))
    except (ValueError, OSError, RecursionError) as err:
        parser.error(str(err))
    print(json.dumps(result, indent=2))
    return 1 if result['status'] == 'Hold' else 0


if __name__ == '__main__':
    raise SystemExit(main())
