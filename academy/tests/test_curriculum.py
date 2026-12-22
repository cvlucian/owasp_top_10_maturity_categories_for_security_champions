"""Release checks across courses, cases, coding fixtures and the private reference service."""
import itertools
import json
import shutil
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import core
from labs import solutions
from labs.run import cases


class Curriculum(unittest.TestCase):
    def test_agenda_and_links(self):
        cat = core.load()
        courses = cat['courses']
        self.assertEqual(len(courses), 27)
        self.assertEqual(len(set(cat['courseOrder'])), 27)
        self.assertEqual(sum(len(c['questions']) for c in courses.values()), 109)
        self.assertEqual(len(cat['edition']['paths']), 9)
        self.assertEqual(set(courses), set().union(*cat['edition']['paths'].values()))
        workshops = cat['workshops']
        self.assertEqual(sum(b-a for a,b,_ in workshops['agenda']), 15)
        for field in ('decision', 'change', 'evidence', 'guide', 'action'):
            self.assertEqual(len(set(case[field] for case in workshops['cases'].values())), 27)
        self.assertEqual(len({c['ref'] for c in courses.values()}), 27)
        for code, c in courses.items():
            with self.subTest(code=code):
                self.assertGreaterEqual(len(c['trace']), 3)
                self.assertTrue(c['goal'] and c['practical'] and c['bridge'])
                self.assertEqual(len(c['rubric']), 3)
                self.assertIn('| '+code+' |', (core.ROOT/'docs/transfer.md').read_text())
                self.assertTrue(c['ref'] in (core.ROOT/('docs/ai-native.md' if code.startswith('DLC') else 'docs/course-review.md')).read_text())
        field_guide = core.ROOT.parent/'docs/exercises.md'
        if field_guide.exists() and (core.ROOT.parent/'data/catalogue.json').is_file():
            anchors = field_guide.read_text().splitlines()
            for c in courses.values():
                self.assertIn('### '+c['ref'], anchors)

    def test_incomplete_workshop_cannot_ship(self):
        with tempfile.TemporaryDirectory() as d:
            staged = Path(d)/'candidate'
            shutil.copytree(core.ROOT/'content', staged)
            file = staged/'workshops.json'
            ws = core.read(file)
            ws['agenda'][-1][1] = 16
            file.write_text(json.dumps(ws))
            with self.assertRaises(ValueError):
                core.load(folder=staged)
            ws['agenda'][-1][1] = 15
            del ws['cases']['OPS2']
            file.write_text(json.dumps(ws))
            with self.assertRaises(ValueError):
                core.load(folder=staged)

    def test_every_possible_selection(self):
        for code, course in core.load()['courses'].items():
            for seed in ('one', 'second order', code):
                qs = core.quiz(course, seed, True)
                answers = [q['correct'] for q in qs]
                for i, q in enumerate(qs):
                    raw = course['questions'][i]
                    expected = {raw['options'][n] for n in raw['correct']}
                    self.assertEqual(q['count'], 2 if 'two' in q['ask'].lower().split() else 1, q['ask'])
                    for pick in itertools.combinations(range(len(q['options'])), q['count']):
                        actual = {q['options'][j] for j in pick}
                        trial = answers[:i]+[list(reversed(pick))]+answers[i+1:]
                        result = core.grade(course, seed, trial)
                        self.assertEqual(result['passed'], actual == expected, (code, i, pick))
                        self.assertEqual(result['items'][i]['why'], raw['why'])
                        self.assertEqual(result['score'] == 100, actual == expected)

    def test_all_coding_fixtures(self):
        totals = Counter()
        for code, function, args, want in cases():
            got = getattr(solutions, function)(*args)
            self.assertIs(type(got), type(want))
            self.assertEqual(got, want)
            totals[code] += 1
        self.assertEqual(totals, dict.fromkeys(('DEV1','OPS1','AI01','AI04','AI02','DEV4'), 8))

    def test_every_control(self):
        controls = core.load()['controls']
        self.assertEqual(len(controls), 16)
        facts = {c['signal']:True for c in controls.values()} | {'upstream':True}
        self.assertEqual(core.evaluate(controls, facts, controls)['decision'], 'No additional block')
        for k,c in controls.items():
            changed = facts | {c['signal']:False}
            self.assertEqual(core.evaluate(controls, changed, controls)['reasons'], [k])
            self.assertEqual(core.evaluate([], changed | {'upstream':False}, controls)['decision'], 'Block')


class PrivatePath(unittest.TestCase):
    def test_all_assignments_and_reviews(self):
        from test_academy import Installation
        # Reuse the disposable installation without registering its tests twice.
        school = Installation('test_training')
        self.addCleanup(school.doCleanups)
        school.setUp()
        call = school.call
        courses = school.cat['courses']
        data = dict(learners=['learner'], courses=list(courses), due=core.date(3))
        self.assertEqual(call('manager', 'assign', data)['assigned'], 27)
        state = call('learner')
        self.assertEqual(set(state['workshops']['cases']), set(courses))
        for a in state['tasks']:
            code = a['course']
            c = courses[code]
            seed = school.row(a['id'])['seed']
            questions = core.quiz(c, seed, True)
            for q in state['courses'][code]['questions']:
                self.assertNotIn('correct', q)
                self.assertNotIn('why', q)
            answers = [q['correct'] for q in questions]
            bad = next(i for i in range(len(questions[0]['options'])) if i not in answers[0])
            attempt = dict(id=a['id'], rev=a['rev'], work=c['practical'], proof='Fixture-'+code, ack=True)
            self.assertFalse(call('learner','submit',dict(attempt,turn=0,answers=[[bad]]+answers[1:]))['passed'])
            seed = school.row(a['id'])['seed']
            answers = [q['correct'] for q in core.quiz(c, seed, True)]
            self.assertTrue(call('learner','submit',dict(attempt,turn=1,answers=answers))['passed'])
            mark = dict(id=a['id'],turn=2,human=True,note='Synthetic test of review criteria',approve=True)
            call('reviewer','mark',dict(mark,rubric=[False]*len(c['rubric'])),status=400)
            call('reviewer','mark',dict(mark,rubric=[True]*len(c['rubric'])))
        records = call('manager','export')['assignments']
        self.assertEqual(Counter(r['state'] for r in records), {'Complete':27})
        self.assertTrue(all(len(r['attempts'])==2 for r in records))
