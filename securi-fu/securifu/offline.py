"""The offline edition: the whole house in one zip file, for a computer that has no network or should not use it.

It holds the software, the website and the lessons that this academy has signed. It learns what is new
over MCP from the address where it came from, and checks both signatures with the fingerprint it brought along.
"""

import io
import json
import zipfile

from . import __version__
from .config import PACKAGE, folder
from .keys import fingerprint

START = '''#!/usr/bin/env python3
"""Securi Fu, the offline edition.

python3 start.py                      open the house on this computer
python3 start.py update               fetch new editions from the academy, over MCP
python3 start.py update --save FILE   fetch them into a file, for a computer without a network
python3 start.py update --from FILE   take them from such a file
"""

import os
import pathlib
import subprocess
import sys
import threading
import webbrowser

HERE = pathlib.Path(__file__).resolve().parent
if sys.version_info < (3, 12):
    sys.exit("Securi Fu needs Python 3.12 or newer. You have " + sys.version.split()[0] + ".")
try:
    import cryptography  # noqa: F401
except ImportError:
    sys.exit("One package is missing. Install it once, while you have a network:\\n\\n  " + sys.executable + " -m pip install cryptography")
for line in (HERE / "settings.env").read_text("utf-8").splitlines():
    if "=" in line and not line.startswith("#"):
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())
os.environ.setdefault("SECURIFU_DATA", str(HERE / "data"))
sys.path.insert(0, str(HERE))
from securifu.cli import main  # noqa: E402

if len(sys.argv) > 1:
    sys.exit(main())
subprocess.Popen([sys.executable, str(HERE / "start.py"), "update", "--quiet"])  # Without a network this ends by itself.
threading.Timer(1.5, webbrowser.open, ["http://localhost:8140/app"]).start()
sys.argv.append("serve")
sys.exit(main())
'''

READ = """Securi Fu, the offline edition {version}

1. You need Python 3.12 or newer and one package: python3 -m pip install cryptography
2. Unpack this file and run: python3 start.py
3. Your browser opens your house. Sign in with {owner}. The link appears on the page, because no mail is sent.

Everything works without a network: all teachers, talks, practice, exams, records, the guards and the MCP server at http://localhost:8140/mcp for the agents on this computer.

New editions of the lessons come from {site}/mcp. The house asks there when it starts and there is a network, and you can ask at any time: python3 start.py update
For a computer that never has a network, fetch them on another one with --save FILE and carry the file over: python3 start.py update --from FILE
Every edition is signed twice, and this house takes over only what fits the keys with this fingerprint:
{key}

Certificates from this house are signed with its own keys. They count where you trust this computer. Certificates that others can check without you come from {site}.
Your data stay in the folder data next to this file. Nothing is sent to us.
"""


def files():
    """What goes into the pack: the code, the website and the company."""
    for name, home in (("securifu", PACKAGE), ("web", folder("web")), ("company", folder("company"))):
        for path in sorted(home.rglob("*")):
            parts = path.relative_to(home).parts
            if path.is_file() and not any(part.startswith((".", "__pycache__", "_web", "_company")) for part in parts) and path.suffix != ".pyc" and (name, parts[0]) != ("company", "teachers"):
                yield f"{name}/{'/'.join(parts)}", path.read_bytes()


def pack(academy, owner):
    """The zip file for one person, who becomes the owner of the house in it."""
    site, key = academy.site, fingerprint(academy.keys.did_document(academy.site))
    settings = "\n".join(["# The settings of this house", "SECURIFU_PRIVATE=yes", f"SECURIFU_OWNERS={owner}", "SECURIFU_SITE=http://localhost:8140",
                          "# Where new editions come from, and the fingerprint of the keys that have to be on them", f"SECURIFU_UPSTREAM={site}", f"SECURIFU_UPSTREAM_KEY={key}", "SECURIFU_UPSTREAM_TAKE=yes", ""])
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, "w") as out:
        def put(name, content):
            item = zipfile.ZipInfo(f"securi-fu/{name}", (2026, 1, 1, 0, 0, 0))
            item.external_attr, item.compress_type = 0o644 << 16, zipfile.ZIP_STORED if name.endswith((".webp", ".woff2", ".png", ".jpg")) else zipfile.ZIP_DEFLATED
            out.writestr(item, content)
        put("start.py", START)
        put("READ ME FIRST.txt", READ.format(version=__version__, owner=owner, site=site, key=key))
        put("settings.env", settings)
        for name, content in files():
            put(name, content)
        for doc in academy.company.teachers.values():  # The lessons as they are today, and not as they were when the software was built.
            put(f"company/teachers/{doc['id']}.json", json.dumps({key_: value for key_, value in doc.items() if key_ not in ("news", "missed")}, ensure_ascii=False, indent=2) + "\n")
    return raw.getvalue()
