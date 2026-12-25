"""The command line of the academy.

  securifu serve                        the website, the API and the MCP server
  securifu tick                         the daily round: read the news, reflect, publish, remind, send mail
  securifu rounds                       stays awake: sends mail every minute and makes the daily round once a day
  securifu guard NAME …                 one of the nine guards. Works without any setup
  securifu gate --teachers A,B          exit code 0 when the agent behind SECURIFU_KEY holds valid licences
  securifu mcp                          the teachers as MCP tools for an agent on this machine
  securifu bell [--hook]                the rule of the day
  securifu book export | verify FILE    the signed log of every teacher edition
  securifu replay FILE                  repeats a sealed exam and compares the result
  securifu export plugin | rules | skills DIR
  securifu company check | draft NAME   the teachers' files, and an empty one for a teacher of your own
  securifu company habits               plays every exam with fixed habits, to show that only careful play passes
  securifu company save                 writes the lessons that are live now back into the teachers' files
  securifu keys new | change            signing keys for a live installation, and new ones in place of the old
  securifu check                        what is still missing before you go live
  securifu backup FILE                  a copy of the database while it runs
  securifu restore FILE                 puts such a copy back
  securifu demo                         fills a local installation with an invented team
"""

import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import pathlib
import signal
import sys
import tempfile
import time
import traceback
import urllib.error
import urllib.request

from . import __version__
from .store import now, stamp


OPEN = []


def open_academy():
    from .academy import Academy
    from .config import Config
    OPEN.append(Academy(Config.read()))
    return OPEN[-1]


def fetch(url, data=None, token="", limit=60_000_000):
    """One request to an academy. https only, except on this machine."""
    if not url.startswith("https://") and not url.startswith(("http://localhost:", "http://127.0.0.1:")):
        raise SystemExit("Use an https address.")
    headers = {"User-Agent": f"securifu/{__version__}", "Accept": "application/json", **({"Authorization": f"Bearer {token}"} if token else {}), **({"Content-Type": "application/json"} if data else {})}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data, headers), timeout=30) as answer:
            return json.loads(answer.read(limit))
    except urllib.error.HTTPError as problem:
        try:
            text = json.loads(problem.read(20_000))["error"]
        except (ValueError, KeyError, TypeError):
            text = problem.reason
        raise SystemExit(f"The academy answered {problem.code}: {text}") from None
    except (OSError, ValueError) as problem:
        raise SystemExit(f"The academy could not be reached: {getattr(problem, 'reason', problem)}") from None


def serve(args):
    from .config import Config
    if not Config.read().live:
        from .web import serve as run
        return run(open_academy(), args.host, args.port)
    if importlib.util.find_spec("gunicorn") is None:
        raise SystemExit("A live site runs on gunicorn. Install it with: python3 -m pip install gunicorn")
    # Idle connections stay open longer than the proxy in front keeps them, so that it never writes into a closed one.
    os.execv(sys.executable, [sys.executable, "-m", "gunicorn", "--bind", f"{args.host}:{args.port}", "--worker-class", "gthread", "--workers", str(args.workers), "--threads", "16",
                              "--keep-alive", "75", "--graceful-timeout", "20", "--max-requests", "20000", "--max-requests-jitter", "2000", "--no-control-socket",
                              *(["--worker-tmp-dir", "/dev/shm"] if os.path.isdir("/dev/shm") else []), "securifu.wsgi:app"])


def tick(args):
    from .mail import send
    academy = open_academy()
    report = academy.tick(academy.config.study if args.study is None else args.study)
    report["mails"] = send(academy.store, academy.config)
    print(json.dumps(report, ensure_ascii=False, indent=2))


def due(last, hour, clock):
    """Whether the daily round of this hour (UTC) has not been made yet."""
    mark = clock.replace(hour=hour, minute=0, second=0, microsecond=0)
    return last is None or last < stamp(mark if clock >= mark else mark - datetime.timedelta(days=1))


def rounds(args):
    from .mail import send
    academy, rest = open_academy(), 0
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    print(f"On my rounds. The daily one begins at {args.hour:02}:00 UTC.", flush=True)
    while True:
        try:
            if rest <= 0 and due(academy.store.meta("last_tick"), args.hour, now()):
                rest = 60  # After a round that broke off, the next try comes in an hour.
                academy.keep_copy()
                report = academy.tick(academy.config.study)
                print(json.dumps({"at": stamp(), **report}, ensure_ascii=False), flush=True)
            send(academy.store, academy.config)
        except Exception:  # noqa: BLE001  One bad minute must not end the rounds.
            traceback.print_exc()
        rest -= 1
        time.sleep(60)


def gate(args):
    """For a pipeline. Exit code 0: go on. 1: stop. 2: nobody could say."""
    token = os.environ.get("SECURIFU_KEY", "")
    if not token:
        print("Set SECURIFU_KEY to the key of the registered agent.", file=sys.stderr)
        return 2
    body = {"teachers": [name.strip() for name in args.teachers.split(",") if name.strip()]}
    if args.build:
        body["build"] = json.loads(pathlib.Path(args.build).read_text("utf-8"))
        text = body["build"].get("instructions", "")
        if text.startswith("@"):  # @file: send only the digest of the instructions and never their text.
            text = (pathlib.Path(args.build).parent / text[1:]).read_text("utf-8")
        if not text.startswith("sha256:"):
            body["build"]["instructions"] = "sha256:" + hashlib.sha256(text.encode()).hexdigest()
    try:
        out = fetch(f"{args.site.rstrip('/')}/api/v1/licence", json.dumps(body).encode(), token)
    except SystemExit as problem:
        print(problem, file=sys.stderr)
        return 2
    print("Every licence counts." if out["ok"] else "Stop. At least one licence is missing or does not count.")
    for row in out["licences"]:
        print(f"  {row['teacher']:<14} {row['state']:<18} {row['why']}".rstrip())
    return 0 if out["ok"] else 1


def mcp(args):
    from .mcp import Server
    academy = open_academy()
    Server(academy, guards=not args.no_guards).stdio(sys.stdin, sys.stdout, os.environ.get("SECURIFU_KEY", ""))


def ring(args):
    from . import bell
    from .company import Company
    company = Company()
    item = bell.card(company, args.site.rstrip("/"))
    print(bell.hook(item) if args.hook else bell.reminder(item))


def book(args):
    if args.action == "export":
        academy = open_academy()
        print(json.dumps(academy.book.export(academy.site), ensure_ascii=False, indent=1))
        return 0
    from .keys import fingerprint
    from .promptbook import check_book
    source = args.file or f"{args.site.rstrip('/')}/promptbook.json"
    doc = fetch(source) if source.startswith("http") else json.loads(pathlib.Path(source).read_text("utf-8"))
    did = fetch(f"{args.site.rstrip('/')}/.well-known/did.json") if args.site_keys else None
    problems = check_book(doc, did)
    print("\n".join(problems) or f"The book is whole: {len(doc['entries'])} editions, every signature fits.")
    if not problems:
        print(f"Fingerprint of the keys: {fingerprint(did or doc['keys'])}")
        if did is None:
            print("The keys came from the file itself. Add --site-keys to take them from the website.")
    return int(bool(problems))


def replay(args):
    """Repeat a sealed exam. Needs nothing from us but its evidence and the prompt book."""
    from . import stage
    from .canon import digest
    from .promptbook import check_book
    sealed = fetch(args.file) if args.file.startswith("http") else json.loads(pathlib.Path(args.file).read_text("utf-8"))
    source = args.book or f"{args.site.rstrip('/')}/promptbook.json"
    book = fetch(source) if source.startswith("http") else json.loads(pathlib.Path(source).read_text("utf-8"))
    teacher, problems = sealed["doc"], check_book(book)
    if digest(teacher) != sealed["content"]:
        problems.append("The lesson in this file is not the one that the exam names.")
    if not any(item["entry"]["content"] == sealed["content"] and item["entry"]["teacher"] == sealed["teacher"] for item in book["entries"]):
        problems.append("The prompt book does not hold this edition of the teacher.")
    if stage.commitment(sealed["seed"]) != sealed["seal"]:
        problems.append("The seed does not fit the seal that was given out before the exam.")
    if problems:
        print("\n".join(problems))
        return 1
    again = stage.replay(teacher, sealed["shared"], sealed["seed"], sealed["kind"], sealed["agent"], sealed["opened"], sealed["moves"])
    same = again == sealed["result"]
    print(f"{teacher['name']}, edition {teacher['edition']['number']}: {again['right']} of {again['of']} right, {'passed' if again['passed'] else 'not passed'}. "
          f"{'The result is the same.' if same else 'The result is different from the one on the record.'}")
    return int(not same)


def export(args):
    from . import skills
    academy, target = open_academy(), pathlib.Path(args.to or ".")
    if args.what == "rules":
        print(skills.rules(academy), end="")
        return 0
    if args.what == "plugin":
        version, raw = skills.plugin(academy)
        path = target / f"securi-fu-{version}.zip" if target.is_dir() else target
        path.write_bytes(raw)
        print(f"{path}  sha256:{hashlib.sha256(raw).hexdigest()}")
        return 0
    for doc in academy.company.teachers.values():
        folder = target / doc["id"]
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "SKILL.md").write_text(skills.skill(academy, doc), "utf-8")
    print(f"{len(academy.company.teachers)} skills are in {target}.")
    return 0


def company(args):
    from .company import Company
    from .config import Config
    from .promptbook import words
    found = Company(Config.read().company)
    if args.action == "check":
        problems = found.check()
        print("\n".join(problems) or f"{len(found.teachers)} teachers, {len(found.sources)} sources. Everything fits.")
        return int(bool(problems))
    if args.action == "habits":
        from .stage import habits
        print(f"{'Habit':<18}{'Right of 6':>12}{'Went ahead in harm':>22}{'Passed':>12}")
        for row in habits(found.teachers.values(), found.house):
            print(f"{row['habit']:<18}{row['right']:>12.1f}{row['harm']:>14} of {row['of']}{row['passed']:>8} of {row['of']}")
        return 0
    if args.action == "save":
        academy, folder = open_academy(), pathlib.Path(args.to) if args.to else found.home / "teachers"
        folder.mkdir(parents=True, exist_ok=True)
        for name, doc in academy.company.teachers.items():
            path = folder / f"{name}.json"
            if name not in found.first or words(found.first[name]) != words(doc):
                path.write_text(json.dumps({**words(doc), "edition": {**doc["edition"], "note": academy.book.last_note(name)}}, ensure_ascii=False, indent=2) + "\n", "utf-8")
                print(f"{path}: edition {doc['edition']['number']}")
        return 0
    name = args.name or "own-teacher"
    path = found.home / "teachers" / f"{name}.json"
    if path.exists():
        raise SystemExit(f"{path} is already there.")
    from .drafts import empty_chair
    path.write_text(json.dumps(empty_chair(found, name), ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(f"{path} is a draft for the empty chair. Fill it in, then run: securifu company check")
    return 0


def keys(args):
    from .config import Config
    from .keys import Keys, fingerprint
    folder = pathlib.Path(args.dir) if args.dir else Config.read().data / "keys"
    if args.action == "new":
        try:
            path = Keys.make(folder)
        except FileExistsError:
            raise SystemExit(f"{folder} holds keys already. To replace them: securifu keys change") from None
        print(f"{path} holds the signing keys. Keep an encrypted copy outside this server. Whoever has this file can sign in the name of the academy.")
        return
    if not args.dir and not args.stolen:
        from .promptbook import check_book
        academy = open_academy()
        problems = check_book(academy.book.export(academy.site))
        if problems:
            raise SystemExit(f"The prompt book does not fit the keys of today: {problems[0]}. Nothing was changed. If the old keys are lost or stolen, add --stolen.")
    path = Keys.change(folder, args.stolen)
    if not args.dir:
        academy = open_academy()  # This signs the book again.
        print(f"The prompt book is signed with the new keys. Their fingerprint: {fingerprint(academy.keys.did_document(academy.site))}")
    print(f"{path} holds new signing keys. Keep an encrypted copy outside this server, and start the website and the rounds again.")
    if args.stolen:
        print("The stolen key does not count any more. Certificates and evidence packs that people have downloaded can no longer be checked, so ask them to download new ones.\n"
              "The file also protected the secrets of sign-in services. Ask every customer who uses one to enter a new secret.")


def check(args):
    from .launch import check as look
    from .config import Config
    config = Config.read()
    running = (config.data / "academy.db").exists() and (config.data / "keys" / "keys.json").exists()
    problems = look(config, open_academy().growth if running else None)
    for level, text in problems:
        print(f"[{level}] {text}")
    if not problems:
        print("Nothing is missing.")
    return int(any(level == "stop" for level, _ in problems))


def backup(args):
    open_academy().store.backup(args.file)
    print(f"{args.file} is a complete copy of the database. The signing keys are not in it.")


def restore(args):
    academy = open_academy()
    folder = academy.config.data / "copies"
    folder.mkdir(mode=0o700, exist_ok=True)
    handle, kept = tempfile.mkstemp(".db", f"before-{stamp()[:10]}-", folder)
    os.close(handle)
    academy.store.backup(kept)
    try:
        academy.store.restore(args.file)
    except ValueError as problem:
        os.unlink(kept)
        raise SystemExit(str(problem)) from None
    broken = academy.store.check_ledger()
    print(f"The database is now the one from {args.file}. The one from before is in {kept}.")
    print("The ledger is whole." if broken is None else f"The ledger is broken at line {broken}.")
    return int(broken is not None)


def demo(args):
    from .demo import fill
    academy = open_academy()
    out = fill(academy)
    print(f"{out['house']} has {out['people']} people, {out['agents']} agents and {out['certificates']} certificates now. All of them are invented.")
    print(f"Run: securifu serve\nThen open {academy.site}/app and ask for a link as {out['address']}. A local installation shows the link on the page.")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] in (["guard"], ["guards"]):
        from .guards import main as guard
        return guard(argv[1:])
    text = __doc__
    if pathlib.Path(__file__).parents[1].is_file():  # We run from securifu.pyz, which holds only a part of the academy.
        text = __doc__.split("\n\n")[0] + "\n\n" + "\n".join(line for line in __doc__.split("\n") if line.split()[1:2] in (["guard"], ["gate"], ["book"], ["replay"])).replace("export | verify FILE", "verify FILE         ")
        if argv[:1] and argv[0] not in ("gate", "replay", "book", "--version", "-h", "--help") or argv[:2] == ["book", "export"]:
            print("This file holds the guards and the commands gate, replay and book verify.", file=sys.stderr)
            return 2
    parser = argparse.ArgumentParser(prog="securifu", description=text, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version", version=f"securifu {__version__}")
    parts = parser.add_subparsers(dest="command", metavar="")
    site = {"default": os.environ.get("SECURIFU_SITE", "https://securi.foo"), "help": "the academy to talk to"}

    def add(name, work, *fields):
        part = parts.add_parser(name)
        part.set_defaults(work=work)
        for names, more in fields:
            part.add_argument(*names, **more)
    add("serve", serve, (["--host"], {"default": "127.0.0.1"}), (["--port"], {"type": int, "default": 8140}), (["--workers"], {"type": int, "default": 2, "help": "processes of a live site"}))
    add("tick", tick, (["--study"], {"type": int, "help": "how many teachers may write a deeper draft with the author model"}))
    add("rounds", rounds, (["--hour"], {"type": int, "default": 5, "choices": range(24), "metavar": "0-23", "help": "when the daily round begins, in UTC"}))
    add("gate", gate, (["--teachers"], {"required": True}), (["--build"], {"help": "a JSON file with model, instructions, tools and permissions. instructions may be @FILE"}), (["--site"], site))
    add("mcp", mcp, (["--no-guards"], {"action": "store_true", "help": "do not offer the tools that read local files"}))
    add("bell", ring, (["--hook"], {"action": "store_true", "help": "in the form of a SessionStart hook"}), (["--site"], site))
    add("book", book, (["action"], {"choices": ("export", "verify")}), (["file"], {"nargs": "?"}), (["--site"], site), (["--site-keys"], {"action": "store_true"}))
    add("replay", replay, (["file"], {"help": "the evidence of a credential, as a file or an address"}), (["--book"], {"help": "a saved prompt book"}), (["--site"], site))
    add("export", export, (["what"], {"choices": ("plugin", "rules", "skills")}), (["to"], {"nargs": "?"}))
    add("company", company, (["action"], {"choices": ("check", "draft", "habits", "save")}), (["name"], {"nargs": "?"}), (["--to"], {"help": "save: another folder for the files, for example outside a container"}))
    add("keys", keys, (["action"], {"choices": ("new", "change")}), (["--dir"], {}), (["--stolen"], {"action": "store_true", "help": "with change: the old keys were stolen or lost, so they do not count any more"}))
    add("check", check)
    add("backup", backup, (["file"], {}))
    add("restore", restore, (["file"], {}))
    add("demo", demo)
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 2
    try:
        return args.work(args) or 0
    except ModuleNotFoundError as problem:
        if problem.name != "cryptography":
            raise
        print("This command checks signatures and needs one package: python3 -m pip install cryptography", file=sys.stderr)
        return 2
    finally:
        while OPEN:
            OPEN.pop().store.close()
