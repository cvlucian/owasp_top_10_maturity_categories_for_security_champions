"""Cross-check the published estimate, build and private server."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from contextlib import closing

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import ROOT, load, read
from build import build, render
from tools.estimate import estimate, FIXTURE
import server


class Portability(unittest.TestCase):
    def test_numbers(self):
        e = read(FIXTURE)
        self.assertEqual(estimate(e), {
            'characters': [(1002,342),(1432,380),(1900,480)],
            'input': 1084, 'output': 301, 'total': 1385})
        self.assertEqual(estimate(e,False)['total'],1073)
        self.assertIn('0 AI tokens',render())
        doc=(ROOT/'docs/self-hosting.md').read_text()
        for row,(chars,reply) in zip(e['turns'],estimate(e)['characters']):
            base=len(e['brief'])
            ask=len(row['learner'])
            expected='| '+' | '.join(f'{n:,}' for n in [base,ask,chars-base-ask,chars,reply])+' |'
            self.assertIn(expected,doc)

    def test_private_installation(self):
        profile = ROOT/'examples/harbour.json'
        cat = load(profile)
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d)/'intranet'/'learning'
            dest.mkdir(parents=True)
            build(dest/'index.html',profile)
            self.assertEqual(list(dest.iterdir()),[dest/'index.html'])
            html = (dest/'index.html').read_text()
            self.assertIn("connect-src 'none'", html)
            self.assertIn('data-edition="customer"',html)
            self.assertIn('Admissions policy 4.2', html)
            self.assertNotIn('window.ACADEMY_FILE=',html)
            with self.assertRaises(ValueError):
                render(profile,hosted=True)
            db = Path(d)/'pilot.db'
            server.init(db)
            server.provision(db,'booth','learner')
            with closing(server.connect(db)) as conn:
                state = server.actions(conn,cat,'booth','learner','state',{})
            self.assertEqual(state['org']['chair']['owner'],'Duty manager')
            self.assertNotIn('questions',state['courses']['AI01'])
            headers=[]
            src=b''.join(server.application({'REQUEST_METHOD':'GET','PATH_INFO':'/organisation.js'},
                                          lambda status,h:headers.append(status)))
            self.assertEqual(headers,['200 OK'])
            self.assertIn(b'function localChair()',src)

    def test_overlays_and_revision(self):
        p=ROOT/'examples/northbank.json'
        base=load(p)
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)/'profile.json'
            cfg=read(p)
            cfg['chair']=read(ROOT/'examples/harbour.json')['chair']
            f.write_text(json.dumps(cfg))
            extra=load(f)
            self.assertEqual(extra['courses'],base['courses'])
            self.assertNotEqual(extra['contextRev'],base['contextRev'])
            for key,value in [('case','unknown'),('owner','short\nname'),('evidence',''),
                              ('rule','tiny'),('permissions','new'),('owner','A'*181)]:
                with self.subTest(key=key):
                    bad=copy.deepcopy(cfg)
                    bad['chair'][key]=value
                    f.write_text(json.dumps(bad))
                    with self.assertRaises(ValueError):
                        load(f)

