"""The public reader is a byte-for-byte copy of the standalone edition."""
import base64
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build import render, fingerprint
from core import ROOT


class Download(unittest.TestCase):
    def test_reader_copy(self):
        hosted = render(hosted=True)
        reader = render()
        b64 = re.search(r"window\.ACADEMY_FILE='([^']+)'", hosted).group(1)
        self.assertEqual(base64.b64decode(b64, validate=True), reader.encode('utf-8'))
        self.assertNotIn("window.ACADEMY_FILE='", reader)
        self.assertNotIn('data-edition="web"', reader)
        for page in (reader, hosted):
            self.assertIn("connect-src 'none'" if page==reader else "connect-src https://api.github.com/gists/;", page)
            self.assertIn(fingerprint(page.split('<script>')[1].split('</script>')[0]), page)
            self.assertIn(fingerprint(page.split('<style>')[1].split('</style>')[0]), page)
            self.assertNotIn('Northbank', page)

    def test_company_profile_never_hosted(self):
        with self.assertRaises(ValueError):
            render(ROOT / 'examples/northbank.json', hosted=True)

    def test_guardian_owl_across_editions(self):
        from tempfile import TemporaryDirectory
        from build import BRAND, ICONS, PUBLIC_ASSETS, build
        from server import application

        web = (ROOT/'web/index.html').read_text()
        reader = render()
        self.assertIn('alt="Security Champions Academy"', web)
        self.assertIn('data-act="nav" data-id="Study"', web)
        self.assertNotIn('/brand/', reader)
        self.assertIn('img-src data:;', reader)
        with TemporaryDirectory() as folder:
            dst = Path(folder)/'index.html'
            build(dst, hosted=True)
            page = dst.read_text()
            self.assertLess(page.index('Content-Security-Policy'), page.index('rel="icon"'))
            self.assertNotIn('og:image',reader)
            for asset in PUBLIC_ASSETS:
                self.assertEqual((dst.parent/asset).read_bytes(),(BRAND/asset).read_bytes())
                self.assertIn('/'+asset,page)
            for name,mime in {**ICONS,'SCA-Header-primary.svg':'image/svg+xml'}.items():
                path = '/brand/'+name
                self.assertIn(path, web)
                binary = (BRAND/name).read_bytes()
                uri = 'data:'+mime+';base64,'+base64.b64encode(binary).decode()
                self.assertIn(uri, reader)
                self.assertIn('./'+name if name in ICONS else uri, page)
                response = []
                result = application({'PATH_INFO':path,'REQUEST_METHOD':'GET'},
                                     lambda status,h: response.append((status,dict(h))))
                self.assertEqual(response[0][0],'200 OK')
                self.assertEqual(response[0][1]['Content-Type'],mime)
                self.assertEqual(b''.join(result),binary)
            response = []
            application({'PATH_INFO':'/brand/unused.svg','REQUEST_METHOD':'GET'},
                        lambda status,h: response.append(status))
            self.assertEqual(response,['404 Not Found'])
