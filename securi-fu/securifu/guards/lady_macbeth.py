"""Lady Macbeth looks for keys and passwords in files and in the whole git history.

She never prints a key, never tries one and never sends one anywhere. A key that was public has to be
revoked first. Cleaning the file comes last.
"""

import hashlib
import json
import math
import os
import pathlib
import re
import subprocess

from .common import CannotRun, Report, common_options, count, files, finish, read_text, shown

# name, pattern (group 1 is the secret when there is one), level, where to revoke it
KNOWN = [
    ("aws-access-key", r"\b((?:AKIA|ASIA)[A-Z2-7]{16})\b", "high", "AWS console, IAM, access keys"),
    ("aws-secret-key", r"(?i)aws.{0,30}?(?:secret|sk).{0,20}?['\"= :]([A-Za-z0-9/+]{40})(?![A-Za-z0-9/+=])", "high", "AWS console, IAM, access keys"),
    ("github-token", r"\b(gh[pousr]_[A-Za-z0-9]{36,255}|github_pat_[A-Za-z0-9_]{80,})\b", "high", "GitHub, settings, developer settings, tokens"),
    ("gitlab-token", r"\b(gl(?:pat|dt|rt|cbt|ptt)-[A-Za-z0-9_-]{20,})", "high", "GitLab, preferences, access tokens"),
    ("slack-token", r"\b(xox[abeprs]-[A-Za-z0-9-]{10,})", "high", "Slack, your apps, OAuth and permissions"),
    ("slack-webhook", r"(https://hooks\.slack\.com/(?:services|workflows)/[A-Za-z0-9+/]{30,})", "high", "Slack, your apps, incoming webhooks"),
    ("google-api-key", r"\b(AIza[0-9A-Za-z_-]{35})\b", "high", "Google Cloud console, APIs and services, credentials"),
    ("google-client-secret", r"\b(GOCSPX-[A-Za-z0-9_-]{28})", "high", "Google Cloud console, APIs and services, credentials"),
    ("stripe-key", r"\b((?:sk|rk)_live_[0-9A-Za-z]{20,})\b", "high", "Stripe dashboard, developers, API keys"),
    ("anthropic-key", r"\b(sk-ant-[a-z]{3,8}\d{2}-[A-Za-z0-9_-]{60,})", "high", "Claude Console, API keys"),
    ("openai-key", r"\b(sk-(?:proj-|svcacct-|admin-)?[A-Za-z0-9_-]{20,}T3BlbkFJ[A-Za-z0-9_-]{20,})", "high", "OpenAI platform, API keys"),
    ("huggingface-token", r"\b(hf_[A-Za-z]{34})\b", "high", "Hugging Face, settings, access tokens"),
    ("npm-token", r"\b(npm_[A-Za-z0-9]{36})\b", "high", "npm, access tokens"),
    ("pypi-token", r"\b(pypi-AgEIcHlwaS5vcmc[A-Za-z0-9_-]{50,})", "high", "PyPI, account settings, API tokens"),
    ("azure-storage-key", r"AccountKey=([A-Za-z0-9+/]{86}==)", "high", "Azure portal, storage account, access keys, rotate"),
    ("azure-client-secret", r"(?<![\w~.-])([A-Za-z0-9_~.-]{3}8Q~[A-Za-z0-9_~.-]{34})(?![\w~.-])", "high", "Microsoft Entra, app registrations, certificates and secrets"),
    ("digitalocean-token", r"\b(do[opr]_v1_[a-f0-9]{64})\b", "high", "DigitalOcean, API, tokens"),
    ("sendgrid-key", r"\b(SG\.[\w-]{22}\.[\w-]{43})\b", "high", "SendGrid, settings, API keys"),
    ("telegram-token", r"\b(\d{8,10}:AA[A-Za-z0-9_-]{33})\b", "high", "Telegram, BotFather, revoke"),
    ("securifu-key", r"\b(sf_(?:agent|org|scim)_[A-Za-z0-9_-]{43})\b", "high", "securi.foo, your team, keys"),
    ("private-key", r"(-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY(?: BLOCK)?-----)", "high", "Everywhere the public half is trusted"),
    ("database-address", r"\b(?:postgres(?:ql)?|mysql|mariadb|mongodb(?:\+srv)?|rediss?|amqps?)://[^:@\s/'\"]{0,60}:([^@\s'\"]{4,100})@", "high", "The database, change the password"),
    ("signed-token", r"\b(eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,})", "medium", "The service that signed it"),
]
KNOWN = [(name, re.compile(pattern), level, where) for name, pattern, level, where in KNOWN]
GENERIC = re.compile(r"(?i)(?:pass(?:word|wd|phrase)?|pwd|secret|token|api[_-]?key|access[_-]?key|client[_-]?secret|auth[_-]?key)[\"']?\s*(?:=>|:=|[:=])\s*[\"']([^\"'\s]{8,200})[\"']")
PLACEHOLDER = re.compile(r"(?i)example|sample|changeme|change[_-]me|placeholder|dummy|fake|redacted|your[_-]|xxxx|\*\*\*|\.\.\.|^<.*>$|^\$|\{\{|\$\{|^%|process\.env|os\.environ|getenv|^(.)\1+$|test[_-]?(?:key|token|secret|password)?$")
QUIET = re.compile(r"(?:^|/)(?:package-lock\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|uv\.lock|Cargo\.lock|go\.sum|composer\.lock)$|\.(?:min\.js|map|svg|woff2?)$")


def entropy(text):
    return -sum(n / len(text) * math.log2(n / len(text)) for n in (text.count(c) for c in set(text)))


def secrets_in(line):
    """All secrets in one line: (rule, level, secret, where to revoke)."""
    out, taken = [], []
    if len(line) > 20_000:
        line = line[:20_000]
    for name, pattern, level, where in KNOWN:
        for match in pattern.finditer(line):
            secret = match.group(1)
            if PLACEHOLDER.search(secret) or any(match.start(1) < end and match.end(1) > start for start, end in taken):
                continue
            taken.append(match.span(1))
            out.append((name, level, secret, where))
    for match in GENERIC.finditer(line):
        secret = match.group(1)
        if PLACEHOLDER.search(secret) or any(match.start(1) < end and match.end(1) > start for start, end in taken) or entropy(secret) < 3.1:
            continue
        if not (re.search(r"\d", secret) and re.search(r"[A-Za-z]", secret)) and entropy(secret) < 3.8:
            continue
        out.append(("written-password", "medium", secret, "The service it belongs to"))
    return out


def masked(secret):
    """Enough to recognise a key in a list, never enough to use it."""
    if secret.startswith("-----"):
        return "a private key"
    head = 4 if len(secret) >= 24 else 0
    return f"{secret[:head]}… ({len(secret)} characters)"


def ticket(rule, place):
    """A stable name for one finding, made without the secret."""
    return hashlib.sha256(f"{rule}\0{place}".encode()).hexdigest()[:12]


def _git(folder, *command):
    """Run git without letting the repository's own settings start programs."""
    env = {**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_OPTIONAL_LOCKS": "0", "GIT_PAGER": "cat", "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"}
    safe = ["-c", "core.fsmonitor=false", "-c", "log.showSignature=false", "-c", "core.hooksPath=" + os.devnull, "-c", "safe.directory=*", "-c", "core.quotePath=false"]
    return subprocess.Popen(["git", *safe, "-C", str(folder), "--no-pager", *command], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)


def added_lines(folder, *command):
    """Every added line of a git diff or log: (commit, date, path, line number, text)."""
    process, commit, day, path, number = _git(folder, *command), "", "", "", 0
    with process.stdout as stream:
        for raw in stream:
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            if line.startswith("\x01"):
                commit, day = line[1:].split(" ")[:2]
            elif line.startswith("+++ "):
                path = line[6:] if line.startswith("+++ b/") else ""
            elif line.startswith("@@"):
                match = re.match(r"@@ -\S+ \+(\d+)", line)
                number = int(match.group(1)) if match else 0
            elif line.startswith("+") and path:
                yield commit, day, path, number, line[1:]
                number += 1
    if process.wait() not in (0, -13):
        raise CannotRun(f"git could not read {folder}.")


def allowed(folder):
    path = pathlib.Path(folder, ".lady-macbeth.json")
    if not path.exists():
        return {}
    try:
        items = json.loads(path.read_text("utf-8"))["allow"]
        return {item["ticket"]: item["why"] for item in items if item.get("why")}
    except (ValueError, KeyError, TypeError):
        raise CannotRun(".lady-macbeth.json needs a list called allow, with a ticket and a reason for each entry.") from None


def options(parser):
    parser.add_argument("path", nargs="?", default=".", help="a folder or repository")
    parser.add_argument("--history", action="store_true", help="read every commit of every branch as well")
    parser.add_argument("--staged", action="store_true", help="read only what is about to be committed")
    common_options(parser)


def run(args):
    folder, report, seen = pathlib.Path(args.path), Report("lady-macbeth", "Lady Macbeth"), {}
    if not folder.exists():
        raise CannotRun(f"{folder} does not exist.")
    allow = allowed(folder if folder.is_dir() else folder.parent)

    def keep(rule, level, secret, where, path, line, commit="", day=""):
        entry = seen.setdefault((rule, secret), {"level": level, "where": where, "places": [], "commits": []})
        if commit:
            entry["commits"].append((day, commit, path, line))
        elif (path, line) not in entry["places"]:
            entry["places"].append((path, line))

    if args.staged:
        report.looked = 1
        for _, _, path, line, text in added_lines(folder, "diff", "--cached", "-U0", "--no-ext-diff", "--no-textconv", "--no-color"):
            for found in secrets_in(text) if not QUIET.search(path) else ():
                keep(*found, path, line)
    else:
        for item in files([folder]):
            text = read_text(item)
            path = shown(item)
            if text is None or QUIET.search(path):
                continue
            report.looked += 1
            for line, content in enumerate(text.splitlines(), 1):
                for found in secrets_in(content):
                    keep(*found, path, line)
        if args.history:
            commits = set()
            for commit, day, path, line, text in added_lines(folder, "log", "--all", "-p", "-U0", "--no-ext-diff", "--no-textconv", "--no-color", "--format=%x01%H %cs", "-m", "--first-parent"):
                commits.add(commit)
                for found in secrets_in(text) if not QUIET.search(path) else ():
                    keep(*found, path, line, commit, day)
            report.looked += len(commits)
    skipped = 0
    for (rule, secret), entry in seen.items():
        path, line = entry["places"][0] if entry["places"] else entry["commits"][-1][2:]
        name = ticket(rule, path)
        if name in allow:
            skipped += 1
            continue
        text = f"{rule.replace('-', ' ')}, {masked(secret)}."
        if entry["commits"]:
            day, commit = min(entry["commits"])[:2]
            text += f" In the history since {day} (commit {commit[:9]})."
            text += "" if entry["places"] else " The latest version no longer shows it. The key still works until someone revokes it."
        others = len(entry["places"]) - 1
        text += f" Also in {count(others, 'other place')}." if others > 0 else ""
        report.add(rule, entry["level"], f"{text} Ticket {name}.", path, line if entry["places"] else 0, f"Revoke it first: {entry['where']}. Then read the sign-in log since that day.", "CWE-798")
    if skipped:
        report.note(f"{skipped} accepted by .lady-macbeth.json")
    if not args.history and not args.staged and (folder / ".git").exists():
        report.note("Only the latest version was read. Use --history to read every commit.")
    return finish(report, args)
