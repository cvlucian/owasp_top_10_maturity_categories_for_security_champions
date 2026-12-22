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
