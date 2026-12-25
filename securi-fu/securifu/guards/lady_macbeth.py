"""Lady Macbeth looks for keys and passwords in files and in the git history.

She never prints a key, never tries one and never sends one anywhere. A key that was public has to be
revoked first. Cleaning the file comes last.

With --history she reads every commit that a branch, a tag or the stash still leads to, and its message.
"""

import ast
import hashlib
import json
import math
import os
import pathlib
import re
import subprocess
import tempfile

from .common import CannotRun, Report, at_most, common_options, count, files, finish, plain, shown, surroundings

# name, words of which one is always there, pattern (group 1 is the secret), level, where to revoke it
KNOWN = [
    ("aws-access-key", "akia asia", r"\b((?:AKIA|ASIA)[A-Z2-7]{16})\b", "high", "AWS console, IAM, access keys"),
    ("aws-secret-key", "aws", r"(?i)aws.{0,30}?(?:secret|sk).{0,20}?['\"= :]([A-Za-z0-9/+]{40})(?![A-Za-z0-9/+=])", "high", "AWS console, IAM, access keys"),
    ("github-token", "ghp_ gho_ ghu_ ghs_ ghr_ github_pat_", r"\b(gh[pousr]_[A-Za-z0-9]{36,255}|github_pat_[A-Za-z0-9_]{80,255})\b", "high", "GitHub, settings, developer settings, tokens"),
    ("gitlab-token", "glpat- gldt- glrt- glcbt- glptt-", r"\b(gl(?:pat|dt|rt|cbt|ptt)-[A-Za-z0-9_-]{20,300})", "high", "GitLab, preferences, access tokens"),
    ("slack-token", "xox", r"\b(xox[abeprs]-[A-Za-z0-9-]{10,300})", "high", "Slack, your apps, OAuth and permissions"),
    ("slack-webhook", "hooks.slack.com", r"(https://hooks\.slack\.com/(?:services|workflows)/[A-Za-z0-9+/]{30,300})", "high", "Slack, your apps, incoming webhooks"),
    ("google-api-key", "aiza", r"\b(AIza[0-9A-Za-z_-]{35})\b", "high", "Google Cloud console, APIs and services, credentials"),
    ("google-client-secret", "gocspx-", r"\b(GOCSPX-[A-Za-z0-9_-]{28})", "high", "Google Cloud console, APIs and services, credentials"),
    ("stripe-key", "k_live_", r"\b((?:sk|rk)_live_[0-9A-Za-z]{20,300})\b", "high", "Stripe dashboard, developers, API keys"),
    ("anthropic-key", "sk-ant-", r"\b(sk-ant-[a-z]{3,8}\d{2}-[A-Za-z0-9_-]{60,300})", "high", "Claude Console, API keys"),
    ("openai-key", "t3blbkfj", r"(?<![A-Za-z0-9_-])(sk-(?:proj-|svcacct-|admin-)?[A-Za-z0-9_-]{20,300}?T3BlbkFJ[A-Za-z0-9_-]{20,300})", "high", "OpenAI platform, API keys"),
    ("huggingface-token", "hf_", r"\b(hf_[A-Za-z]{34})\b", "high", "Hugging Face, settings, access tokens"),
    ("npm-token", "npm_", r"\b(npm_[A-Za-z0-9]{36})\b", "high", "npm, access tokens"),
    ("pypi-token", "pypi-ageichlwas5vcmc", r"\b(pypi-AgEIcHlwaS5vcmc[A-Za-z0-9_-]{50,1000})", "high", "PyPI, account settings, API tokens"),
    ("azure-storage-key", "accountkey=", r"AccountKey=([A-Za-z0-9+/]{86}==)", "high", "Azure portal, storage account, access keys, rotate"),
    ("azure-client-secret", "8q~", r"(?<![\w~.-])([A-Za-z0-9_~.-]{3}8Q~[A-Za-z0-9_~.-]{34})(?![\w~.-])", "high", "Microsoft Entra, app registrations, certificates and secrets"),
    ("digitalocean-token", "_v1_", r"\b(do[opr]_v1_[a-f0-9]{64})\b", "high", "DigitalOcean, API, tokens"),
    ("sendgrid-key", "sg.", r"\b(SG\.[\w-]{22}\.[\w-]{43})\b", "high", "SendGrid, settings, API keys"),
    ("telegram-token", ":aa", r"\b(\d{8,10}:AA[A-Za-z0-9_-]{33})\b", "high", "Telegram, BotFather, revoke"),
    ("securifu-key", "sf_", r"\b(sf_(?:agent|org|scim)_[A-Za-z0-9_-]{43})\b", "high", "securi.foo, your team, keys"),
    ("private-key", "-----begin", r"(-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY(?: BLOCK)?-----)", "high", "Everywhere the public half is trusted"),
    ("database-address", "://", r"\b(?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|rediss?|amqps?)://[^:@\s/'\"]{0,60}:([^@\s'\"]{4,100})@", "high", "The database, change the password"),
    ("signed-token", ".eyj", r"(?<![A-Za-z0-9_-])(eyJ[A-Za-z0-9_-]{10,4000}\.eyJ[A-Za-z0-9_-]{20,8000}\.[A-Za-z0-9_-]{20,2000})", "medium", "The service that signed it"),
]
KNOWN = [(name, words.split(), re.compile(pattern), level, where) for name, words, pattern, level, where in KNOWN]
WORDS = r"(?:pass(?:word|wd|phrase)?|pwd|secret|token|api[_-]?key|access[_-]?key|client[_-]?secret|auth[_-]?key)"
GENERIC = re.compile(rf"(?i){WORDS}[\"']?\s{{0,20}}(?:=>|:=|[:=])\s{{0,20}}[\"']([^\"'\s]{{8,200}})[\"']")
BARE = re.compile(rf"(?i){WORDS}[ \t]{{0,20}}[:=][ \t]{{0,20}}([A-Za-z0-9!%&*+,./:;=?@^_~-]{{8,200}})(?=\s|$)")
SETTINGS = re.compile(r"(?i)(?:^|/)\.env[^/]*$|(?:^|[/.])(?:env|envrc|npmrc|pypirc|credentials|secrets?|properties|ini|cfg|conf|cnf|toml|ya?ml|tfvars|tfstate|sh|bash|dockerfile|containerfile)(?:\.(?:local|prod\w*|dev\w*|staging|test|bak|old|orig|dist|j2|tpl))?$")
NAMES = re.compile(r"[./]*[a-z]+\d{0,4}(?:[-_./:](?:[a-z]+\d{0,4}|\d{1,4}))+")  # db-credentials-v2, /run/secrets/db_password
PLACEHOLDER = re.compile(r"(?i)example|sample|changeme|change[_-]me|placeholder|dummy|fake|redacted|your[_-]|xxxx|\*\*\*|\.\.\.|^<.*>$|^\$|\{\{|\$\{|^%|process\.env|os\.environ|getenv|^(.)\1+$|test[_-]?(?:key|token|secret|password)?$")
QUIET = re.compile(r"(?:^|/)(?:package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|uv\.lock|Cargo\.lock|go\.sum|composer\.lock)$|\.(?:min\.js|map|svg|woff2?)$")
BLOCK, OVERLAP = 1_000_000, 16_000
GIT = {"GIT_ALLOW_PROTOCOL": "none", "GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1", "GIT_GRAFT_FILE": os.devnull, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"}
HERE = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_QUARANTINE_PATH", "XDG_CONFIG_HOME")  # A hook of git says with these where it is.
FORM = ("-p", "--text", "-U0", "--inter-hunk-context=0", "--src-prefix=a/", "--dst-prefix=b/", "--no-renames", "--no-relative", "--no-color", "--no-ext-diff", "--no-textconv", "--submodule=short", "--ignore-submodules=all", "-O" + os.devnull)


def entropy(text):
    return -sum(n / len(text) * math.log2(n / len(text)) for n in (text.count(c) for c in set(text)))


def secrets_in(text, path=""):
    """All secrets in a text, in their order: (rule, level, secret, where to revoke it, position). The name of the file says which forms count."""
    small, out, taken = text.lower(), [], bytearray(len(text))
    loose = [pattern for pattern, fits in ((GENERIC, not QUIET.search(path)), (BARE, SETTINGS.search(path) and not QUIET.search(path))) if fits]
    for name, words, pattern, level, where in (*KNOWN, *(("written-password", ("pass", "pwd", "secret", "token", "key"), pattern, "medium", "The service it belongs to") for pattern in loose)):
        for match in pattern.finditer(text) if any(word in small for word in words) else ():
            secret, (start, end) = match.group(1), match.span(1)
            if 1 in taken[start:end] or PLACEHOLDER.search(secret):
                continue
            if name == "written-password" and (entropy(secret) < (3.1 if re.search(r"\d", secret) and re.search(r"[A-Za-z]", secret) else 3.8) or pattern is BARE and NAMES.fullmatch(secret)):
                continue
            taken[start:end] = b"\1" * (end - start)
            out.append((name, level, secret, where, start))
    return sorted(out, key=lambda item: item[4])


def blocks(pieces, number):
    """Text in blocks that end where a line ends: (number of the first line, text, whether it was cut). A very long line comes in parts that overlap."""
    have, size = [], 0
    for piece in pieces:
        have.append(piece.replace(b"\0", b""))  # So text in UTF-16 can be read as well.
        size += len(have[-1])
        if size < BLOCK:
            continue
        raw = b"".join(have)
        cut = raw.rfind(b"\n") + 1
        yield number, (raw[:cut] or raw).decode("utf-8", "replace"), not cut
        number += raw.count(b"\n")
        have = [raw[cut:] if cut else raw[-OVERLAP:]]
        size = len(have[0])
    yield number, b"".join(have).decode("utf-8", "replace"), False


def found_in(pieces, path, number=1):
    """All secrets in a stream of bytes: (rule, level, secret, where to revoke it, line)."""
    for number, text, more in blocks(pieces, number):
        position = 0
        for rule, level, secret, where, start in secrets_in(text, path):
            if more and start + len(secret) == len(text):
                continue  # The next part has all of it.
            number += text.count("\n", position, start)
            position = start
            yield rule, level, secret, where, number


def ticket(rule, place, secret):
    """A name for one finding. Another key in the same place gets another name. It takes a moment to make, so that nobody finds a weak password by trying."""
    return hashlib.scrypt(secret.encode(), salt=f"{rule}\0{place}".encode(), n=2**13, r=8, p=1).hex()[:12]


def without_keys(path):
    """A path that shows no key, even when somebody has called a file like one."""
    for _, _, secret, _, _ in secrets_in(path):
        path = path.replace(secret, "(a key)")
    return path


class Git:
    """Reads a repository without starting anything that its settings name, and without fetching anything."""

    def __init__(self, folder, *command):
        safe = ("core.fsmonitor=false", "core.hooksPath=" + os.devnull, "core.quotePath=true", "core.bigFileThreshold=2g", "log.showSignature=false", "log.showRoot=true", "log.mailmap=false", "advice.graftFileDeprecated=false")
        self.command = ["git", *(word for item in safe for word in ("-c", item)), "-C", str(folder), "--no-pager", *command]

    def __enter__(self):
        self.words = tempfile.TemporaryFile()
        try:
            self.process = subprocess.Popen(self.command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=self.words, env={**surroundings(HERE), **GIT})
        except OSError as problem:
            self.words.close()
            raise CannotRun(f"git could not be started: {problem.strerror}. Install it to read the history.") from None
        return self.process.stdout

    def __exit__(self, kind, *_):
        with self.words, self.process.stdout:
            if kind:
                self.process.kill()
            if self.process.wait() and not kind:
                self.words.seek(0)
                said = self.words.read(9000).decode("utf-8", "replace")
                raise CannotRun(f"git could not read everything. It says: {plain(said[max(0, said.find('fatal: ')):], 220)}")


def added(stream):
    """Every added text in the output of git log or git diff: (commit, date, path, first line, pieces of bytes)."""
    commit = day = path = ""
    while line := stream.readline(BLOCK):
        if line[:1] == b"\0":
            commit, _, day = line[1:].decode().strip().partition(" ")
            yield commit, day, f"message of commit {commit[:9]}", 1, message(stream)
        elif line.startswith(b"+++ "):
            name = line[4:].rstrip(b"\n").removesuffix(b"\t")  # Git puts a tab after a name with spaces, and a name with odd letters in quotes.
            path = (ast.literal_eval("b" + name.decode()) if name[:1] == b'"' else name)[2:].decode("utf-8", "replace")
        elif match := re.match(rb"@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", line):
            yield commit, day, path, int(match[2]), change(stream, int(match[1] or 1), int(match[3] or 1))


def message(stream):
    """The message of a commit. It ends with a zero byte, which cannot be a part of it."""
    while (line := stream.readline(BLOCK)) and not line.endswith(b"\0\n"):
        yield line
    yield line


def change(stream, old, new):
    """The added lines of one change. Its head says how many lines follow, so no line can pass for something else."""
    while (old > 0 or new > 0) and (line := stream.readline(BLOCK)):
        kind = line[:1]
        old, new = old - (kind in b"- \n"), new - (kind in b"+ \n")
        line = line[1:]
        while True:
            if kind == b"+":
                yield line
            if not line or line.endswith(b"\n"):
                break
            line = stream.readline(BLOCK)


def allowed(folder):
    path = pathlib.Path(folder, ".lady-macbeth.json")
    if not path.is_file():
        return {}
    try:
        items = json.loads(path.read_text("utf-8"))["allow"]
        return {item["ticket"]: item["why"] for item in items if item.get("why")}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise CannotRun(".lady-macbeth.json needs a list called allow, with a ticket and a reason for each entry.") from None


def options(parser):
    parser.add_argument("path", nargs="?", default=".", help="a folder or repository")
    parser.add_argument("--history", action="store_true", help="read every commit of every branch and tag as well")
    parser.add_argument("--staged", action="store_true", help="read only what is about to be committed")
    common_options(parser)


def run(args):
    folder, report, seen = pathlib.Path(args.path), Report("lady-macbeth", "Lady Macbeth"), {}
    if not folder.exists():
        raise CannotRun(f"{folder} does not exist.")
    allow, home = allowed(folder if folder.is_dir() else folder.parent), folder if folder.is_dir() else folder.parent

    def keep(rule, level, secret, where, line, path, commit="", day=""):
        entry = seen.setdefault((rule, secret), {"level": level, "where": where, "places": {}, "commits": []})
        if commit:
            entry["commits"].append((day, commit, path, line))
        else:
            entry["places"][path, line] = True

    def look(path):
        name = shown(path)
        for *item, _ in secrets_in(name):
            keep(*item, 0, name)
        try:
            with open(path, "rb") as stream, at_most(120):
                for item in found_in(iter(lambda: stream.read(BLOCK), b""), name):
                    keep(*item, name)
        except (OSError, CannotRun) as problem:
            report.missed(without_keys(name), getattr(problem, "strerror", None) or problem)

    if args.staged:
        paths = set()
        with Git(home, "diff", "--cached", *FORM) as stream:
            for _, _, path, line, pieces in added(stream):
                paths.add(path)
                for item in found_in(pieces, path, line):
                    keep(*item, path)
        report.looked = len(paths)
    else:
        for path in files([folder], report):
            report.looked += 1
            look(path)
        if args.history:
            commits = set()
            try:
                with Git(home, "rev-parse", "--is-shallow-repository") as stream:
                    if stream.read().strip() == b"true":
                        report.missed(folder, "This is a shallow clone, so the older commits are not here. Get them with: git fetch --unshallow")
                with Git(home, "log", "--all", *FORM, "--diff-merges=first-parent", "--root", "--encoding=UTF-8", "--format=%x00%H %cs%n%B%x00") as stream:
                    for commit, day, path, line, pieces in added(stream):
                        commits.add(commit)
                        for item in found_in(pieces, path, line):
                            keep(*item, path, commit, day)
            except CannotRun as problem:
                report.missed(f"The history of {folder}", problem)
            report.looked += len(commits)
            if (home / ".gitmodules").exists():
                report.note("Submodules have a history of their own. Run her in each of them.")
    skipped = 0
    for (rule, secret), entry in seen.items():
        path, line = next(iter(entry["places"])) if entry["places"] else entry["commits"][-1][2:]
        name = ticket(rule, path, secret)
        if name in allow:
            skipped += 1
            continue
        text = f"{rule.replace('-', ' ')}{'' if rule == 'private-key' else f', {len(secret)} characters'}."
        if entry["commits"]:
            day, commit = min(entry["commits"])[:2]
            text += f" In the history since {day} (commit {commit[:9]})."
            text += "" if entry["places"] else " The latest version no longer shows it. The key still works until someone revokes it."
        others = len(entry["places"]) - 1
        text += f" Also in {count(others, 'other place')}." if others > 0 else ""
        report.add(rule, entry["level"], f"{text} Ticket {name}.", without_keys(path), line if entry["places"] else 0, f"Revoke it first: {entry['where']}. Then read the sign-in log since that day.", "CWE-798")
    if skipped:
        report.note(f"{skipped} accepted by .lady-macbeth.json")
    if not args.history and not args.staged and (home / ".git").exists():
        report.note("Only the latest version was read. Use --history to read every commit.")
    return finish(report, args)
