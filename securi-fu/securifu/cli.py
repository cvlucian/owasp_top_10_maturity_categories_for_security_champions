"""The command line of the academy.

  securifu serve                        the website, the API and the MCP server
  securifu tick                         the daily round: read the news, reflect, publish, remind, send mail
  securifu rounds                       stays awake: sends mail every minute and makes the daily round once a day
  securifu vault days | get FILE        the daily copies in the place of the running copy, and one of them as a file
  securifu guard NAME …                 one of the nine guards. Works without any setup
  securifu gate --teachers A,B          exit code 0 when the agent behind SECURIFU_KEY holds valid licences
  securifu mcp                          the teachers as MCP tools for an agent on this machine
  securifu talk TEACHER                 a training with one teacher in this terminal
  securifu bell [--hook]                the rule of the day
  securifu book export | verify FILE    the signed log of every teacher edition
  securifu replay FILE                  repeats a sealed exam and compares it with the signed certificate
  securifu export plugin | rules | skills | site DIR
  securifu company check | draft NAME   the teachers' files, and an empty one for a teacher of your own
  securifu company habits               plays every exam with fixed habits, to show that only careful play passes
  securifu company save                 writes the lessons that are live now back into the teachers' files
  securifu keys new | change            signing keys for a live installation, and new ones in place of the old
  securifu check                        what is still missing before you go live
  securifu backup FILE                  a copy of the database while it runs
  securifu restore FILE                 puts such a copy back. What was withdrawn or removed since stays so
  securifu demo                         fills a local installation with an invented team
"""

import argparse
import contextlib
import datetime
import hashlib
import http.client
import importlib.util
import json
import os
import pathlib
import shutil
import signal
import sys
import tempfile
import time
import traceback
import urllib.error
import urllib.request

from . import __version__
from .canon import loads
from .store import now, stamp


OPEN = []


def open_academy():
    from .academy import Academy
    from .config import Config
    OPEN.append(Academy(Config.read()))
    return OPEN[-1]


def fetch(url, data=None, token="", limit=60_000_000, pauses=(2, 6, 12)):
    """One request to an academy. https only, except on this machine. When it is busy, we ask again after a pause. The key goes to no other address."""
    from .guards.common import Stay, plain, proper
    if not proper(url):
        raise SystemExit("Use an address that begins with https:// and holds no name, password or odd letters.")
    headers = {"User-Agent": f"securifu/{__version__}", "Accept": "application/json", **({"Authorization": f"Bearer {token}"} if token else {}), **({"Content-Type": "application/json"} if data else {})}
    try:
        with urllib.request.build_opener(Stay).open(urllib.request.Request(url, data, headers), timeout=30) as answer:
            return loads(answer.read(limit + 1), limit)
    except urllib.error.HTTPError as problem:
        if problem.code == 503 and pauses:
            time.sleep(pauses[0])
            return fetch(url, data, token, limit, pauses[1:])
        if 300 < problem.code < 400:
            raise SystemExit(f"This address leads on to {plain(problem.headers.get('Location'), 300)}. Check that one and name it yourself.") from None
        try:
            text = loads(problem.read(20_000))["error"]
        except (ValueError, KeyError, TypeError):
            text = problem.reason
        raise SystemExit(f"The academy answered {problem.code}: {plain(text, 300)}") from None
    except (OSError, ValueError, http.client.HTTPException) as problem:
        raise SystemExit(f"The academy could not be reached: {getattr(problem, 'reason', problem)}") from None


def read(source):
    """A JSON document from an address or a file."""
    if source.startswith(("http://", "https://")):
        return fetch(source)
    try:
        return loads(pathlib.Path(source).read_bytes(), 60_000_000)
    except (OSError, ValueError) as problem:
        raise SystemExit(f"{source} cannot be read: {problem}") from None


def serve(args):
    from .config import Config
    config = Config.read()
    if config.vault:  # This machine loses its disk. So one container does everything and keeps a running copy in another place.
        from .alone import run as alone
        return alone(config, args.host, args.port)
    if not config.live:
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


def update(args):
    """New editions from the academy that this house follows: over MCP, or from a file that somebody brought along."""
    from .config import Config
    from .remote import Carried, Remote, save
    config = Config.read()
    if args.save:
        site = config.upstream or args.site.rstrip("/")
        try:
            entries, editions, key = save(Remote(site), args.save, config.upstream_key)
        except (OSError, ValueError, KeyError) as problem:
            raise SystemExit(f"Nothing was saved. {problem}") from None
        print(f"{args.save} holds {editions} lessons and {entries} signed entries from {site}.\nFingerprint of the keys: {key}")
        return 0
    if not config.upstream:
        raise SystemExit("This house follows nobody. Set SECURIFU_UPSTREAM and SECURIFU_UPSTREAM_KEY, or use the offline edition.")
    academy = open_academy()
    made = academy.growth.follow(Carried(args.source) if args.source else None)
    trouble = academy.store.one("SELECT error FROM feeds WHERE id='other'")["error"]
    if args.quiet:
        return 0
    waiting = academy.store.one("SELECT COUNT(*) AS n FROM proposals WHERE state='waiting'")["n"]
    print(trouble or (f"{made} new edition{'s' if made != 1 else ''} from {config.upstream}." + (f" {waiting} wait for your yes backstage." if waiting else "") if made else f"Everything is up to date with {config.upstream}."))
    return int(bool(trouble))


def due(last, hour, clock):
    """Whether the daily round of this hour (UTC) has not been made yet."""
    mark = clock.replace(hour=hour, minute=0, second=0, microsecond=0)
    return last is None or last < stamp(mark if clock >= mark else mark - datetime.timedelta(days=1))


def rounds(args):
    from .mail import MOST, send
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
            while send(academy.store, academy.config) == MOST:
                pass  # There may be more.
        except Exception:  # noqa: BLE001  One bad minute must not end the rounds.
            traceback.print_exc()
        rest -= 1
        time.sleep(60)


def the_vault():
    from .config import Config
    from .vault import Place, Vault
    config = Config.read()
    if not config.vault:
        raise SystemExit("There is no place for a running copy. Set SECURIFU_VAULT and SECURIFU_VAULT_KEY.")
    return config, Vault(Place(config.vault), config.vault_key)


def vault(args):
    """What is in the running copy. A database from there goes back into the house with: securifu restore FILE"""
    _, place = the_vault()
    if args.action == "days":
        print("\n".join(place.days()) or "There is no daily copy yet.")
        return 0
    if not args.file:
        raise SystemExit("Name the file for the copy.")
    found = place.fetch(args.file, args.day)
    if not found:
        raise SystemExit("There is no such copy.")
    print(f"{args.file} is the database as it was at {found['at']}. The signing keys are not in it.")
    return 0


def gate(args):
    """For a pipeline. Exit code 0: go on. 1: stop. 2: nobody could say. Whatever goes wrong on the way, the answer is never 0."""
    token, wanted = os.environ.get("SECURIFU_KEY", ""), [name.strip() for name in args.teachers.split(",") if name.strip()]
    try:
        if not token or not wanted:
            raise SystemExit("Set SECURIFU_KEY to the key of the registered agent." if wanted else "Name at least one teacher.")
        body = {"teachers": wanted}
        if args.build:
            body["build"] = read(args.build)
            text = body["build"].get("instructions", "")
            if text.startswith("@"):  # @file: send only the digest of the instructions and never their text.
                text = (pathlib.Path(args.build).parent / text[1:]).read_text("utf-8")
            if not text.startswith("sha256:"):
                body["build"]["instructions"] = "sha256:" + hashlib.sha256(text.encode()).hexdigest()
        out = fetch(f"{args.site.rstrip('/')}/api/v1/licence", json.dumps(body).encode(), token)
        good = out["ok"] is True and [row["state"] for row in out["licences"]] == ["valid"] * len(wanted)
        lines = [f"  {row['teacher']:<14} {row['state']:<18} {row['why']}".rstrip() for row in out["licences"]]
    except (SystemExit, OSError, ValueError, LookupError, TypeError, AttributeError) as problem:
        print(f"Nobody could say whether the licences count. {problem}", file=sys.stderr)
        return 2
    print("\n".join(["Every licence counts." if good else "Stop. At least one licence is missing or does not count."] + lines))
    return 0 if good else 1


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
    doc = read(args.file or f"{args.site.rstrip('/')}/promptbook.json")
    did = fetch(f"{args.site.rstrip('/')}/.well-known/did.json") if args.site_keys else None
    problems = check_book(doc, did)
    print("\n".join(problems) or f"The book is whole: {len(doc['entries'])} editions, every signature fits.")
    if not problems:
        print(f"Last entry: {doc['entries'][-1]['hash']}\nFingerprint of the keys: {fingerprint(did or doc['keys'])}")
        if did is None:
            print("The keys came from the file itself. Add --site-keys to take them from the website.")
    return int(bool(problems))


def replay(args):
    """Repeat a sealed exam. Needs nothing from us but its evidence, the certificate and the prompt book."""
    from . import credentials, stage
    from .canon import digest
    from .promptbook import check_book
    site = args.site.rstrip("/")
    evidence, book = read(args.file), read(args.book or f"{site}/promptbook.json")
    play, teacher = evidence["play"], evidence["doc"]
    certificate = read(args.certificate or f"{site}/c/{evidence['credential'].rsplit('/', 1)[-1]}.json")
    problems = check_book(book) + credentials.verify(certificate, book["keys"])
    if certificate["credentialSubject"].get("playDigest") != digest(play):
        problems.append("The certificate belongs to another exam.")
    if (digest(teacher), digest(evidence["shared"])) != (play["content"], play["shared"]):
        problems.append("The lesson in this file is not the one that the exam names.")
    if not any((item["entry"]["content"], item["entry"]["teacher"], item["entry"]["edition"]) == (play["content"], play["teacher"], play["edition"]) for item in book["entries"]):
        problems.append("The prompt book does not hold this edition of the teacher.")
    if play["rules"] != stage.RULES:
        problems.append("This exam comes from another version of the stage. Repeat it with the securifu.pyz of its time.")
    if problems:
        print("\n".join(problems))
        return 1
    again = stage.replay(teacher, evidence["shared"], play["seed"], play["kind"], play["agent"], play["opened"], play["moves"])
    same = again == play["result"]
    print(f"{teacher['name']}, edition {play['edition']}: {again['right']} of {again['of']} right, {'passed' if again['passed'] else 'not passed'}. "
          f"{'The certificate and the result are the same.' if same else 'The result is different from the one on the record.'}")
    print(f"The seal that was given out before the exam: {stage.commitment(play['seed'])}")
    return int(not same)


def export(args):
    if args.what == "site":
        from .files import pages
        print(f"{pages(pathlib.Path(args.to or 'dist'))} files and the door for Cloudflare Pages are in {args.to or 'dist'}.")
        return 0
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
    from .audit import change_keys, heads
    from .config import Config
    from .keys import Keys, fingerprint
    from .store import Store
    config = Config.read()
    if args.action == "new":
        folder = pathlib.Path(args.dir) if args.dir else config.data / "keys"
        try:
            path = Keys.make(folder)
        except FileExistsError:
            raise SystemExit(f"{folder} holds keys already. To replace them: securifu keys change") from None
        print(f"{path} holds the signing keys. Keep an encrypted copy outside this server. Whoever has this file can sign in the name of the academy.")
        return
    if args.dir:
        raise SystemExit("A change of keys also signs the database again, so it works on the data folder of this academy. Set SECURIFU_DATA and leave out --dir.")
    with contextlib.closing(Store(config.data / "academy.db")) as store:
        fresh = change_keys(store, config.data / "keys", config.did, config.site, args.stolen)
        ends = heads(store)
    print(f"{config.data / 'keys' / 'keys.json'} holds new signing keys, and everything is signed again. Keep an encrypted copy outside this server. The website and the rounds take the new keys by themselves.\n"
          f"Fingerprint of the new keys: {fingerprint(fresh.did_document(config.site))}\n"
          f"They stand behind the ledger up to line {ends['ledger'][0]}, {ends['ledger'][1]}, and the prompt book up to entry {ends['book'][0]}, {ends['book'][1]}.")
    if args.stolen:
        print("The old key does not count any more. Certificates and evidence packs that people have downloaded can no longer be checked, so ask them to download new ones.\n"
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
    from .config import Config
    from .store import Store
    with contextlib.closing(Store(Config.read().data / "academy.db")) as store:
        store.backup(args.file)
    print(f"{args.file} is a complete copy of the database. The signing keys are not in it.")


def restore(args):
    """It needs only the keys and the file of the database. The academy itself may be in no state to open."""
    from .audit import look
    from .config import Config
    from .copies import put_back
    from .keys import Keys
    from .store import Store
    config = Config.read()
    folder, keys = config.data / "copies", Keys.load(config.data / "keys", config.did, create_trial=not config.live)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with contextlib.closing(Store(config.data / "academy.db")) as store, tempfile.NamedTemporaryFile(dir=folder) as sent:
        if args.file == "-":
            shutil.copyfileobj(sys.stdin.buffer, sent)
            sent.flush()
        try:
            said = put_back(store, keys, config.site, sent.name if args.file == "-" else args.file, folder, args.exactly)
        except ValueError as problem:
            raise SystemExit(str(problem)) from None
        wrong = look(store, keys, config.site)
    print("\n".join([*said, *(["This does not fit:", *wrong[:5]] if wrong else ["Everything fits its signatures. Now start the website and the rounds again, so they begin with this database."])]))
    return int(bool(wrong))


def demo(args):
    from .demo import fill
    academy = open_academy()
    out = fill(academy)
    print(f"{out['house']} has {out['people']} people, {out['agents']} agents and {out['certificates']} certificates now. All of them are invented.")
    print(f"Run: securifu serve\nThen open {academy.site}/app and ask for a link as {out['address']}. A local installation shows the link on the page.")


def talk(args):
    """One training in the terminal, with everything that a visitor of the website would hear."""
    from .house import Refused
    from .training import spoken
    academy = open_academy()
    teacher = academy.company.teacher(args.teacher)
    if not teacher:
        raise SystemExit(f"There is no teacher with this name. The names are: {', '.join(sorted(academy.company.teachers))}.")
    out = academy.trainings.begin(teacher["id"])
    print(spoken(out["say"]))
    while True:
        try:
            line = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if line in ("bye", "exit", "quit"):
            return 0
        try:
            out = academy.trainings.say(out["training"], {"say": line})
        except Refused as no:
            print(f"\n{no}")
            continue
        print("\n" + spoken(out["say"]))
        if not out["done"]:
            print(f"\n[{out['shown']} of {out['of']}]")


def main(argv=None):
    try:
        code = run(sys.argv[1:] if argv is None else argv)
        sys.stdout.flush()
        return code
    except BrokenPipeError:  # Whoever read our output has seen enough, for example `head`.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 2


def run(argv):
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
    add("update", update, (["--save"], {"metavar": "FILE", "help": "fetch the update into a file, for a computer without a network"}), (["--from"], {"dest": "source", "metavar": "FILE", "help": "take the update from such a file"}),
        (["--quiet"], {"action": "store_true"}), (["--site"], site))
    add("rounds", rounds, (["--hour"], {"type": int, "default": 5, "choices": range(24), "metavar": "0-23", "help": "when the daily round begins, in UTC"}))
    add("vault", vault, (["action"], {"choices": ("days", "get")}), (["file"], {"nargs": "?"}), (["--day"], {"metavar": "YYYY-MM-DD", "help": "the copy of one day instead of the last one"}))
    add("gate", gate, (["--teachers"], {"required": True}), (["--build"], {"help": "a JSON file with model, instructions, tools and permissions. instructions may be @FILE"}), (["--site"], site))
    add("mcp", mcp, (["--no-guards"], {"action": "store_true", "help": "do not offer the tools that read local files"}))
    add("talk", talk, (["teacher"], {"help": "a name such as malvolio, or a seat such as A3"}))
    add("bell", ring, (["--hook"], {"action": "store_true", "help": "in the form of a SessionStart hook"}), (["--site"], site))
    add("book", book, (["action"], {"choices": ("export", "verify")}), (["file"], {"nargs": "?"}), (["--site"], site), (["--site-keys"], {"action": "store_true"}))
    add("replay", replay, (["file"], {"help": "the evidence of a credential, as a file or an address"}), (["--certificate"], {"help": "a saved certificate"}), (["--book"], {"help": "a saved prompt book"}), (["--site"], site))
    add("export", export, (["what"], {"choices": ("plugin", "rules", "skills", "site")}), (["to"], {"nargs": "?"}))
    add("company", company, (["action"], {"choices": ("check", "draft", "habits", "save")}), (["name"], {"nargs": "?"}), (["--to"], {"help": "save: another folder for the files, for example outside a container"}))
    add("keys", keys, (["action"], {"choices": ("new", "change")}), (["--dir"], {"help": "with new: another folder for the file"}), (["--stolen"], {"action": "store_true", "help": "with change: the old keys were stolen or lost, so they do not count any more"}))
    add("check", check)
    add("backup", backup, (["file"], {}))
    add("restore", restore, (["file"], {"help": "the copy, or - for one that comes through the pipe"}), (["--exactly"], {"action": "store_true", "help": "also bring back what was withdrawn, removed or closed since the copy"}))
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
    except (LookupError, TypeError, ValueError, AttributeError) as problem:
        if args.work not in (book, replay):
            raise
        raise SystemExit(f"The file does not have the form that we expect: {type(problem).__name__}, {problem}") from None
    finally:
        while OPEN:
            OPEN.pop().store.close()
