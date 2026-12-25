"""Vasantasena lists what a build takes from outside and what can change there without you.

She reads the files that say how something is built or started: pipelines (GitHub, Gitea, Forgejo, GitLab, CircleCI,
Azure and Bitbucket), Dockerfiles, compose and Kubernetes files, npm and Python packages, hooks of pre-commit, shell
scripts, Makefiles, and the MCP servers and hooks in the settings of agents. Build files of other kinds are named and
not read.

Two things are never on her list, because nearly every build has them: the machine that a pipeline service provides,
and the packages of the operating system.

With --age she also asks npm and PyPI how old your direct dependencies are. They see the names of these packages.
"""

import collections
import concurrent.futures
import datetime
import json
import pathlib
import re
import shlex
import tomllib
import urllib.parse
import urllib.request

from .common import CannotRun, Report, at_most, common_options, count, decoded, files, finish, read, shown

PATIENCE, MOST = 20, 200  # seconds for one file, and packages that --age asks for
COMMIT = re.compile(r"[0-9a-f]{40}")
LOCKS = {"package.json": ("package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock", "bun.lockb"), "pyproject.toml": ("uv.lock", "poetry.lock", "pdm.lock", "pylock.toml")}
OTHERS = re.compile(r"(?:Cargo\.(?:toml|lock)|Gemfile(?:\.lock)?|go\.(?:mod|sum)|composer\.(?:json|lock)|pom\.xml|build\.gradle(?:\.kts)?|.+\.(?:csproj|tf|bzl|nix|gemspec)|Package\.swift|pubspec\.yaml|mix\.exs|CMakeLists\.txt|"
                    r"BUILD(?:\.bazel)?|MODULE\.bazel|WORKSPACE|Chart\.yaml|setup\.(?:py|cfg)|Pipfile(?:\.lock)?|Earthfile|Vagrantfile|deno\.jsonc?|yarn\.lock|pnpm-lock\.yaml|bun\.lockb?|uv\.lock|poetry\.lock|pdm\.lock|pylock\.toml|"
                    r"Jenkinsfile|\.travis\.yml|\.?appveyor\.yml|\.drone\.yml|\.woodpecker\.ya?ml|buildspec\.ya?ml|cloudbuild\.ya?ml|Taskfile\.ya?ml|devcontainer\.json)")

# ---- what a script says

GET = r"\b(?:curl|wget|aria2c|iwr|irm|Invoke-WebRequest|Invoke-RestMethod)\b"
GAP = r"(?:[^;&|\"'\n]|\"[^\"\n]{0,500}\"|'[^'\n]{0,500}'|&(?!&)){0,400}"  # The rest of one command. A sign in quotes belongs to it.
SHELL, OTHER = r"(?:ba|z|da|k|a|c|tc|fi)?sh", r"(?:python[\d.]*|node|deno|bun|perl|ruby|php|pwsh|powershell)"
READS = rf"(?:{SHELL}\b(?!\s+(?:-\w*c\b|[^\s\-;&|<>)\"'`#]))|{OTHER}\b(?!\s+(?:-\w*[cemnpr]\b|[^\s\-;&|<>)\"'`#]))|(?:iex|Invoke-Expression)\b|(?:source|\.)\s+/dev/stdin)"  # Runs what comes through the pipe, and no script of its own.
AT_ONCE = re.compile("|".join((
    rf"{GET}{GAP}(?:\|{GAP}){{0,3}}?\|\s*(?:(?:sudo|env|exec|command|nohup)\b[^;&|\n]{{0,80}}?\s)?(?:[\w./-]{{0,80}}/)?{READS}",
    rf"(?:\b(?:{SHELL}|{OTHER}|eval|source|iex|Invoke-Expression)|(?:^|[\s;&|])\.)(?:\s+-\w+){{0,4}}\s*[\"']?(?:&\s*\{{\s*)?(?:<\(|\$\(|`|\(+)\s*{GET}",
    r"\b(?:iex|Invoke-Expression)\b[^\n]{0,200}\bDownloadString\b|\bDownloadString\b[^\n]{0,300}\|\s*(?:iex|Invoke-Expression)\b")), re.I)
CHECKED = re.compile(r"\b(?:sha(?:224|256|384|512)?sum|shasum|Get-FileHash|cosign|gpgv|gpg\b[^\n;&|]{0,200}--verify|minisign|signify|slsa-verifier|openssl\s+dgst|gh\s+attestation)\b", re.I)
SAYS = re.compile(r"\b(?:echo|printf|Write-Host)\s+(?:-\w+\s+){0,3}(?:\"(?:[^\"$`\\]|\$(?!\()|\\.)*\"|'[^']*')(?!\s*[|>])")  # A text on the screen is no command.
SENDS = re.compile(r"\s(?:-X\s*[\"']?(?:POST|PUT|PATCH|DELETE)|--request[\s=]+[\"']?(?:POST|PUT|PATCH|DELETE)|--data\S*|-d|-F|--form|-T|--upload-file)\b")
WORD = re.compile(r"[^\s\"'`/;&|<>()=,]+")  # The name of a file, without its folder
ADDRESS = re.compile(r"(?:https?|ftp)://[^\s\"'`|;<>()]{1,500}")
HOME = re.compile(r"https?://(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\]|169\.254\.169\.254)(?=[:/]|$)")
BEFORE = re.compile(r"\s*(?:[@!({-]+\s*|(?:if|elif|while|until|then|do|else|exec|time|env|command|nohup|sudo(?:\s+-[ugpCh]\s+\S+|\s+-\S+)*)\s+|\w+=(?:\"[^\"]*\"|'[^']*'|[^\s\"']*)\s+)")  # What can stand before the name of a program.
NPM, PY = re.compile(r".@v?\d+\.\d+\.\d+[\w.+-]*$"), re.compile(r"(?:===?|@)\s*\d+(?:\.\w+)*[\w.!+]*$")
TOOLS = [(re.compile(rf"(?:{words})\s+(.+)", re.S), exact, one, re.compile(fixed)) for words, exact, one, fixed in (  # The call, an exact version, whether only the first name is a package, and options that fix the version.
    (r"npx|bunx|pnpx|(?:pnpm|yarn)\s+dlx|npm\s+(?:exec|x)", NPM, True, r"(?!)"),
    (r"uvx|uv\s+tool\s+run|pipx\s+run", PY, True, r"(?!)"),
    (r"(?:npm|pnpm|yarn|bun)\s+(?:i|install|add|global\s+add)", NPM, False, r"(?!)"),
    (r"(?:python[\d.]*\s+-m\s+)?pip[\d.]*\s+install|uv\s+(?:pip|tool)\s+install|pipx\s+install", PY, False, r"--require-hashes\b"),
    (r"go\s+install", re.compile(r"@(?:v\d+\.\d+\.\d+[\w.+-]*|[0-9a-f]{12,40})$"), False, r"(?!)"),
    (r"cargo\s+(?:binstall|install)", NPM, False, r"--(?:version|vers|rev|path)\b"),
    (r"gem\s+install", re.compile(r":\d+(?:\.\w+)+$"), False, r"\s(?:-v|--version)\b"))]
PACKAGE = {"-p", "--package", "--from", "--with", "--spec"}  # Options of the first two that name a package.
VALUE = set("""-r --requirement -c --constraint -i --index-url --extra-index-url -f --find-links -t --target --prefix --root --python --registry -C --dir --loglevel --cache-dir --platform --python-version --only-binary --no-binary
    --implementation --abi --src --proxy --timeout --retries --group --extra --omit --include --workspace -w --filter --git --branch --tag --features --bin --default-index --index --python-preference --upgrade-strategy --config-settings --global-option --log --report --constraints --overrides""".split())
ALONE = {"--rm", "--init", "--privileged", "--read-only", "--tty", "--interactive", "--detach", "--quiet", "--publish-all", "--no-healthcheck", "--all-tags"}


def joined(rows):
    """Lines that belong together become one: after a sign that goes on, and around a pipe. (number of the first line, text)"""
    first, parts = 0, []
    for number, line in rows:
        line = re.sub(r"\$\{\{[^}\n]{0,300}\}\}", lambda found: re.sub(r"\s", "", found[0]), line.strip())  # An expression of the pipeline is one word.
        if not line or line.startswith("#"):
            continue
        if parts and not (parts[-1].endswith(("\\", "`", "|")) or line.startswith("|")):
            yield first, " ".join(part.rstrip("\\`") for part in parts)
            parts = []
        first = first if parts else number
        parts.append(line)
    if parts:
        yield first, " ".join(part.rstrip("\\`") for part in parts)


def bare(command):
    """A command without what stands before the name of the program."""
    while found := BEFORE.match(command):
        command = command[found.end():]
    return command.strip()


def one_line(words):
    """A command that is written as a list of words. What a shell gets with -c is the command itself."""
    program, *rest = [str(word) for word in words] or [""]
    program = program.replace("\\", "/").rpartition("/")[2].removesuffix(".cmd").removesuffix(".exe")
    if len(rest) > 1 and re.fullmatch(rf"{SHELL}|cmd|pwsh|powershell", program) and re.fullmatch(r"-\w*c|/c|-command", rest[0], re.I):
        return " ".join(rest[1:])
    return " ".join([program, *map(shlex.quote, rest)])


def listed(text):
    """The same for a line of a file, when it is such a list."""
    try:
        words = json.loads(text) if text.lstrip().startswith("[") else None
    except (ValueError, RecursionError):
        words = None
    return one_line(words) if isinstance(words, list) else text


def words_of(command):
    try:
        return shlex.split(command, comments=True)
    except ValueError:
        return command.split()


def address(text):
    """The first address in a text, without a password or a question that may be in it."""
    found = ADDRESS.search(text)
    return re.sub(r"//[^/@]*@", "//", found[0]).partition("?")[0] if found else ""


def saved(command):
    """Under which name a command keeps what it downloads. Empty when it keeps nothing."""
    tool, own = re.search(GET, command, re.I)[0].lower(), address(command).rpartition("/")[2] or "index.html"
    if tool == "wget":
        found = re.search(r"\s(?:-\w*O|--output-document)[\s=]{0,3}[\"']?([^\s\"'|;]+)", command)
        name = found[1] if found else own
    elif tool == "aria2c":
        name = own
    else:
        found = re.search(r"\s(?:-\w*o|--output|(?i:-OutFile))[\s=]{1,3}[\"']?([^\s\"'|;]+)", command)
        name = found[1] if found else own if tool == "curl" and re.search(r"\s(?:-\w*O|--remote-name)", command) else ""
    into = re.search(r"(?:(?<![\d&-])>{1,2}\s{0,3}|\|\s*(?:sudo\s+)?tee\s+(?:-a\s+)?)[\"']?([^\s\"'&|>]+)", command)
    name = into[1] if into and not name else name
    return "" if name in ("-", "/dev/null", "/dev/stdout") else name


def newest(command, server=False):
    """The packages that a command takes in whatever version is the newest one that day."""
    for pattern, exact, one, fixed in TOOLS:
        found = pattern.match(command)
        if not found or fixed.search(command):
            continue
        names, words, asked = [], iter(words_of(found[1])), server or not one or not command.startswith(("npx", "npm")) or bool(re.search(r"\s(?:-y|--yes|-p|--package)\b", command))
        for word in words:
            option, _, value = word.partition("=") if word.startswith("-") else ("", "", "")
            if one and option in PACKAGE:
                names.append(value or next(words, ""))
            elif option in VALUE and not value:
                next(words, "")
            elif not option:
                if one and names:
                    break
                names.append(word)
                if one:
                    break
        return [name for name in names if re.match(r"(?:git\+|https?://|github:)|@?[A-Za-z]", name) and not re.search(r"[${()]", name) and not exact.search(name) and not COMMIT.search(name)
                and "#sha256=" not in name and ("://" in name or not re.search(r"\.(?:whl|t?gz|zip|gem)$|^\w+:/|^file:", name)) and (asked or "@" in name[1:])]  # A bare npx mostly starts what the lock file holds.
    return []


def container(command):
    """The image that docker run, pull or create takes."""
    found = re.match(r"(?:docker|podman|nerdctl)\s+(?:container\s+|image\s+)?(?:run|pull|create)\s+(.+)", command, re.S)
    words = iter(words_of(found[1])) if found else ()
    for word in words:
        if not word.startswith("-"):
            return word
        if "=" not in word and word not in ALONE and not re.fullmatch(r"-[itdqPa]+", word):
            next(words, "")
    return ""


def two_registries(name, number, report):
    report.add("two-registries", "high", "With --extra-index-url the highest version wins, whichever registry it comes from.", name, number, "Use one --index-url that serves both kinds of packages.", "CWE-427")


def script(rows, name, report, who="The step", known=()):
    """What some lines of a script take from outside. `rows` holds (number, line)."""
    commands, first, said = list(joined(rows)), len(report.findings), collections.defaultdict(list)
    whole = [(number, SAYS.sub("echo", listed(line))) for number, line in commands]
    single = [(number, part) for number, line in whole for part in re.split(r"&&|\|\||;", line)]
    text = "\n".join(line for _, line in whole)
    checked, fixed, words = CHECKED.search(text), COMMIT.search(text), collections.Counter(WORD.findall(text))
    own = set(re.findall(r"\s(?:-t|--tag)[\s=]{1,3}[\"']?([^\s\"']+)", text))
    for number, line in whole:
        if AT_ONCE.search(line):
            report.add("download-and-run", "high", f"{who} downloads code and runs it at once.", name, number, "Download, compare the digest, then run.", "CWE-494")
    for number, part in single:
        for command in map(bare, part.split("|")):
            if re.match(GET, command, re.I) and (address(command) or "$" in command) and not checked and not AT_ONCE.search(part) and not SENDS.search(part) and not HOME.search(part):
                kept, opened = saved(part), re.search(r"\|\s*(?:sudo\s+)?(?:bsd)?(?:tar|unzip|cpio)\b", part)
                if kept or opened:
                    last = (WORD.findall(kept) or [""])[-1]
                    used = opened or words[last] > WORD.findall(part).count(last)
                    report.add("unchecked-download", "medium" if used else "low", f"{who} downloads {address(command) or 'a file'} and compares no digest{' before it uses it' if used else ''}.", name, number, "Compare the digest directly after the download, for example with sha256sum -c.", "CWE-494")
            if moving := newest(command):
                report.add("moving-tool", "medium", f"{who} takes what is newest on that day: {', '.join(moving[:8])}{' and more' if len(moving) > 8 else ''}.", name, number, "Name the exact version, at best in a lock file with digests.", "CWE-829")
                if re.search(r"\s--extra-index-url\b", command):
                    two_registries(name, number, report)
            if (taken := container(command)) and taken not in own:
                image(taken, name, number, report, known)
            if (found := re.match(r"git\s+clone\s+(.+)", command)) and address(found[1]) and not fixed:
                branch = re.search(r"\s(?:-b|--branch)[\s=]+(\S+)", command)
                report.add("moving-source", "medium", f"{who} clones {address(found[1])} {f'at {branch[1]}, a name that its owner can move' if branch else 'as it is on that day'}.", name, number, "Check out a full commit id after cloning.", "CWE-829")
            if re.match(r"kubectl\s+(?:apply|create|replace)\s", command) and address(command):
                report.add("moving-source", "medium", f"{who} applies {address(command)} as it is on that day.", name, number, "Keep a copy in your repository and review its changes.", "CWE-829")
    for number, line in commands:
        said[number].append(line)
    for item in report.findings[first:]:
        item.detail = "\n".join(said[item.line])


# ---- images and YAML

def settled(value, known=()):
    """Put in the values of variables, as far as the file says what they are."""
    known = dict(known)
    return re.sub(r"\$\{(\w+)(?::?-([^}$]*))?\}|\$(\w+)", lambda m: known.get(m[1] or m[3]) or m[2] or m[0], value)


def image(value, name, number, report, known=(), stages=()):
    """One image. Only a digest fixes it. A tag is a name that its owner can move."""
    value = settled(value.strip().strip("\"'"), known).removeprefix("docker://")
    if not value or "@sha256:" in value or value.lower() in ("scratch", "dockerfile", *stages) or value.startswith((".", "/", "*")):
        return
    if re.search(r"[${%]", value):
        return report.add("unknown-image", "low", f"The image {value} comes from a variable, so this file does not say which one it is.", name, number, "Look where the variable is set. Use a digest there.", "CWE-829")
    tag = value.rpartition("/")[2].partition(":")[2]
    return report.add("moving-image", "medium" if tag in ("", "latest") else "low", f"{value} can point to another image tomorrow.", name, number, "Add the digest: @sha256:…", "CWE-829")


KEY = re.compile(r"(\s*(?:-\s+)*)[\"']?([A-Za-z_][\w.-]{0,60})[\"']?\s*:(?:\s+(.*))?$")
FLOW = re.compile(r"[{,]\s*[\"']?([A-Za-z_][\w.-]{0,60})[\"']?\s*:\s*(\"(?:[^\"\\]|\\.)*\"|'[^']*'|[^,{}]*)")
BLOCK = re.compile(r"[|>][\d+-]*")  # The sign for a text of several lines
LISTS = {"services", "include", "orbs", "image"}
SCRIPTS = {"run", "script", "before_script", "after_script", "command", "commands", "entrypoint", "bash", "pwsh", "powershell", "cmd", "cmds"}


def scalar(value):
    """The plain text of a value: without anchor, quotes and comment."""
    value = re.sub(r"^(?:[&!]\S*\s+)+", "", (value or "").strip())
    if found := re.match(r"\"((?:[^\"\\]|\\.)*)\"", value):
        return re.sub(r"\\(.)", r"\1", found[1])
    if found := re.match(r"'((?:[^']|'')*)'", value):
        return found[1].replace("''", "'")
    return re.split(r"(?:^|\s)#", value)[0].strip()


def folded(rows):
    """Lines that YAML puts together into one. An empty line ends it."""
    out = []
    for number, row in rows:
        if out and out[-1][1] and row.strip():
            out[-1] = out[-1][0], f"{out[-1][1]} {row.strip()}"
        else:
            out.append((number, row.strip()))
    return out


def entries(rows):
    """The commands in a list. An entry with a key of its own, like run or pipe, is left out here, because it comes later by itself."""
    out, skip = [], False
    for number, row in rows:
        if item := re.match(r"\s*-\s+(.*)", row):
            skip, row = bool(KEY.match(item[1])), scalar(item[1])
            row = "" if BLOCK.fullmatch(row) else row
        elif not out and KEY.match(row):
            skip = True
        if not skip:
            out.append((number, row))
    return out


def yaml(text):
    """The keys of a YAML file in their order: (number, column, key, value, the lines that belong to it). Python cannot read YAML by itself, and build files are simple enough for this.
    A script is one value, and what stands in it is not taken for keys."""
    lines, at = text.expandtabs().split("\n"), 0
    while at < len(lines):
        line, at = lines[at], at + 1
        if line.lstrip().startswith("#"):
            continue
        found = KEY.match(line)
        if found:
            number, column, key, value, rows, end = at, len(found[1]), found[2], scalar(found[3]), [], at
            block = value[0] if BLOCK.fullmatch(value) else ""
            while (key in SCRIPTS or block or not value and key in LISTS) and end < len(lines):
                indent = len(lines[end]) - len(lines[end].lstrip())
                if lines[end].strip() and indent <= column and not (indent == column and lines[end].lstrip().startswith("- ")):
                    break
                end += 1
                rows.append((end, lines[end - 1]))
            if key in SCRIPTS and not value:
                rows = entries(rows)
            elif key in SCRIPTS:
                rows, at = rows if block == "|" else folded(rows if block else [(number, value), *rows]), end
            elif block:
                value = " ".join(row.strip() for _, row in rows)
            yield number, column, key, value, rows
        for part in FLOW.finditer(line) if "{" in line and not (found and found[2] in SCRIPTS) else ():
            value = scalar(part[2])
            yield at, len(line) - len(line.lstrip()) + 1, part[1], value, [(at, value)] if part[1] in SCRIPTS else []


OUTSIDE = re.compile(r"\$\{\{[^}$\n]{0,300}?(?:\bgithub\.(?:head_ref\b|event\.(?:issue|pull_request|comment|review|review_comment|discussion|head_commit|commits|pages|workflow_run)[\w.\[\]*]{0,80}\.(?:title|body|message|name|email|ref|label|default_branch|page_name|display_title|head_branch)\b)"
                     r"|\btoJSON\(\s*github(?:\.event)?\s*\))|\$\((?:Build\.SourceVersionMessage|Build\.SourceBranch(?:Name)?|System\.PullRequest\.SourceBranch)\)", re.I)  # The last three belong to Azure.
TRIGGER = re.compile(r"^(?![ \t]*#)[^\n#=.]*\b(pull_request_target|workflow_run|issue_comment)\b", re.M)
STRANGER = re.compile(r"^(?![ \t]*#)[^\n]{0,200}?(?:\b(?:ref|repository)[\"']?\s{0,5}:\s{0,5}[\"']?(?:\$\{\{[^}$\n]{0,300}?(?:pull_request\.head|head_ref|head\.sha|merge_commit_sha|workflow_run\.head_)|refs/pull/)|\bgh\s+pr\s+checkout\b|\bpull/\S{1,60}/(?:head|merge)\b)", re.M)


def included(rows):
    """The parts that a GitLab pipeline takes from elsewhere and that can change there: (line, where it comes from)."""
    parts, first = [], None
    for number, row in rows:
        indent = len(row) - len(row.lstrip())
        if row.lstrip().startswith("- ") and first in (None, indent) or not parts:
            first = indent
            parts.append((number, row))
        else:
            parts[-1] = parts[-1][0], f"{parts[-1][1]}\n{row}"
    for number, part in parts:
        facts = dict(re.findall(r"\b(remote|integrity|project|ref)\s*:\s*[\"']?([^\s\"',}]+)", part))
        plain = re.match(r"\s*(?:-\s+)?[\"']?(https?://[^\s\"']+)", part)
        if (plain or "remote" in facts) and "integrity" not in facts:
            yield number, address(part)
        elif "project" in facts and not COMMIT.fullmatch(facts.get("ref", "")):
            yield number, f"{facts['project']} at {facts.get('ref', 'its latest commit')}"


def pipeline(path, text, report):
    """A workflow or an action of GitHub and its relatives, or the file of another pipeline service."""
    place, name, jobs, rights, before = path.as_posix(), shown(path), False, False, ""
    github, gitlab, azure = bool(re.search(r"/workflows/[^/]+$|(?:^|/)action\.ya?ml$", place)), "gitlab" in place, "azure" in place
    for number, _, key, value, rows in yaml(text):
        jobs, rights, above, before = jobs or key == "jobs", rights or key == "permissions", before, key
        if key in SCRIPTS:
            script(rows, name, report)
            for line, row in rows if github or azure else ():  # Also in a comment of the script, because the expression is filled in first.
                if OUTSIDE.search(row):
                    report.add("outside-text-in-script", "high", "Text that a stranger can write goes straight into a script.", name, line, "Put it into an environment variable and quote it in the script.", "CWE-94")
        elif key in ("uses", "component") and value and value[0] not in "*." and not value.startswith("docker://"):
            action, _, ref = value.split()[0].rpartition("@") if "@" in value else (value, "", "")
            if not COMMIT.fullmatch(ref):
                report.add("moving-action", "low" if action.startswith(("actions/", "github/")) else "medium", f"{action}@{ref} is a name that its owner can move to other code." if ref else f"{action} is taken without any version.",
                           name, number, "Pin the full commit id and keep the version as a comment.", "CWE-829")
        elif key in ("uses", "pipe") or key == "container" and (github or azure and re.search("[:/]", value)) or key == "image" and above != "machine":
            if not value or value[0] == "{":
                value = next((scalar(found[1]) for row in [value, *(row for _, row in rows)] if (found := re.search(r"\bname[\"']?\s*:\s*([^,}]+)", row))), "") if key == "image" else ""
            image(value, name, number, report)
        elif key == "services" and gitlab:
            for line, row in rows or [(number, item) for item in value.strip("[]").split(",")]:
                item = re.sub(r"^\s*-\s+", "", row)
                if found := re.match(r"(?:name\s*:\s*)?([^\s:]+(?::[^\s:]+)*)\s*(?:#.*)?$", item.strip()):
                    image(scalar(found[1]), name, line, report)
        elif key == "include" and gitlab:
            for line, source in included(rows or [(number, value)]):
                report.add("moving-include", "medium", f"A part of this pipeline comes from {source} and can change there.", name, line, "Pin the full commit id, or add integrity to a remote file.", "CWE-829")
        elif key == "orbs":
            for line, row in rows:
                if (found := re.search(r":\s*[\"']?([\w-]+/[\w-]+)@([\w.:-]+)", row)) and not re.fullmatch(r"\d+\.\d+\.\d+", found[2]):
                    report.add("moving-action", "medium", f"{found[1]}@{found[2]} is a name that its owner can move to other code.", name, line, "Name the full version. CircleCI does not let anybody change it afterwards.", "CWE-829")
        elif key == "ref" and azure and not COMMIT.fullmatch(value):
            report.add("moving-include", "medium", f"A part of this pipeline comes from another repository at {value} and can change there.", name, number, "Pin the full commit id.", "CWE-829")
        elif key == "permissions" and value == "write-all":
            report.add("all-permissions", "high", "The workflow token may change everything in the repository.", name, number, "List the few permissions that the job needs.", "CWE-250")
        elif key == "secrets" and value == "inherit":
            report.add("all-secrets", "medium", "Every secret is handed to another workflow.", name, number, "Pass only the secrets that it needs.", "CWE-250")
    if github and jobs and not rights:
        report.add("default-permissions", "low", "The workflow does not say what its token may do.", name, 1, "Add permissions: contents: read at the top.", "CWE-250")
    if github and jobs and (trigger := TRIGGER.search(text)) and STRANGER.search(text):
        report.add("stranger-code-with-secrets", "high", f"{trigger[1]} takes code from a stranger while it holds the repository’s secrets.", name, text.count("\n", 0, trigger.start()) + 1, "Use pull_request, or do not check out the stranger’s code.", "CWE-829")


def compose(path, text, report):
    """A compose file, or a file for Kubernetes."""
    name, keys, above, parents, built = shown(path), list(yaml(text)), [], [], set()
    for place, (_, column, key, _, _) in enumerate(keys):
        while above and keys[above[-1]][1] >= column:
            above.pop()
        parents.append(above[-1] if above else -1)
        above.append(place)
        if key == "build":
            built.add(parents[-1])  # An image that is built here is your own.
    for (number, _, key, value, rows), parent in zip(keys, parents):
        if key in SCRIPTS:
            script(rows, name, report, "The container")
        elif key == "image" and parent not in built:
            image(value, name, number, report)


def hooks(path, text, report):
    """The settings of pre-commit."""
    name = shown(path)
    for number, _, key, value, _ in yaml(text):
        if key == "rev" and not COMMIT.fullmatch(value):
            report.add("moving-hook", "medium", f"A hook is fetched at {value}, a name that its owner can move to other code.", name, number, "Pin the full commit id: pre-commit autoupdate --freeze", "CWE-829")


def dockerfile(path, text, report):
    name, stages, known, todo = shown(path), set(), {}, []
    lines, ends, more = text.split("\n"), [], False
    alone = {line.strip() for line in lines}
    if head := re.match(r"(?:#[^\n]*\n){0,5}?#\s*syntax\s*=\s*(\S+)", text):
        image(head[1], name, text.count("\n", 0, head.start(1)) + 1, report)
    for number, line in enumerate(lines, 1):
        if ends:  # A text inside of an instruction.
            if line.strip() == ends[0]:
                ends.pop(0)
            else:
                todo[-1][1].append((number, line))
        elif line.strip() and not line.lstrip().startswith("#"):
            if more:
                todo[-1][1].append((number, line))
            else:
                word, *rest = line.split(None, 1)
                todo.append((word.upper(), [(number, "".join(rest))]))
            more = line.rstrip().endswith(("\\", "`"))
            ends = [end for end in re.findall(r"(?<!<)<<-?[\"']?(\w+)", line) if end in alone]
    for word, rows in todo:
        number, whole = rows[0][0], " ".join(row.strip().rstrip("\\`") for _, row in rows)
        if word == "ONBUILD":
            word, _, whole = whole.partition(" ")
            rows = [(number, whole)]
        for source in re.findall(r"(?:--from=|\bfrom=)([^\s,\"']+)", whole) if word in ("COPY", "ADD", "RUN") else ():
            if not source.isdigit():
                image(source, name, number, report, known, stages)
        if word == "ARG":
            known.update(re.findall(r"(\w+)=[\"']?([^\s\"']+)", whole))
        elif word == "FROM" and (found := re.match(r"(?:--\S+\s+)*(\S+)(?:\s+AS\s+(\S+))?", whole, re.I)):
            image(found[1], name, number, report, known, stages)
            stages.add((found[2] or "").lower())
        elif word == "ADD" and (address(whole) or "git@" in whole) and "--checksum" not in whole and not COMMIT.search(whole):
            report.add("unchecked-download", "medium", f"ADD fetches {address(whole) or 'a repository'} and compares no digest.", name, number, "Add --checksum=sha256:… or a full commit id.", "CWE-494")
        elif word in ("RUN", "CMD", "ENTRYPOINT", "HEALTHCHECK"):
            script([(number, re.sub(r"^\s*(?:--\w+(?:=\S+)?\s+)+", "", rows[0][1])), *rows[1:]], name, report, "The build" if word == "RUN" else "The container", known.items())


# ---- packages

class Strange(Exception):
    """The file does not have the form that its name promises."""


def table(value):
    """A part of a file that has to be an object, or is not there."""
    if value is not None and not isinstance(value, dict):
        raise Strange
    return value or {}


def structured(text):
    """A JSON file as an object. Lines that are comments are allowed."""
    try:
        return table(json.loads(re.sub(r"(?m)^[ \t]*//.*$", "", text)) or {})
    except (ValueError, RecursionError):
        raise Strange from None


def line_of(text, word):
    """The first line where a word stands in quotes. 0 when there is none."""
    place = text.find(f'"{word}"')
    return text.count("\n", 0, place) + 1 if place >= 0 else 0


def locked(path):
    """Whether a lock file lies beside this file or in a folder above it."""
    return any((folder / lock).exists() for folder in [path.parent, *path.absolute().parent.parents][:5] for lock in LOCKS[path.name])


def package(path, text, report):
    name, doc = shown(path), structured(text)
    wanted = {**table(doc.get("dependencies")), **table(doc.get("devDependencies")), **table(doc.get("optionalDependencies"))}
    if wanted and not locked(path):
        report.add("no-lock-file", "medium", "There is no lock file, so every build may take other versions.", name, 0, "Commit a lock file and build with npm ci.", "CWE-1357")
        for item, version in wanted.items():
            if re.match(r"(?:git\+|https?:|github:|git:)", str(version)) and not re.search(r"#[0-9a-f]{40}$", str(version)):
                report.add("moving-dependency", "medium", f"{item} comes from an address that can change.", name, line_of(text, item), "Pin the full commit id.", "CWE-829")
    for hook, command in table(doc.get("scripts")).items():
        script([(line_of(text, hook), str(command))], name, report, f"The script {hook}")


def package_lock(path, text, report):
    name, doc, scripts, bare, hosts = shown(path), structured(text), [], [], collections.defaultdict(list)
    settings = read(path.parent / ".npmrc", report) if (path.parent / ".npmrc").exists() else b""
    quiet = re.search(rb"(?m)^[ \t]*ignore-scripts[ \t]*=[ \t]*true", settings or b"")
    packages = [(place.rpartition("node_modules/")[2], table(item)) for place, item in table(doc.get("packages")).items() if "node_modules/" in place]
    if not doc.get("packages"):  # The older form
        todo = [doc]
        while todo:
            for item, facts in table(todo.pop().get("dependencies")).items():
                packages.append((item, table(facts)))
                todo.append(table(facts))
        report.note(f"{name} has an older form that does not say which packages bring an install script. Update it with: npm install --package-lock-only")
    for item, facts in packages:
        if facts.get("link") or facts.get("bundled"):
            continue
        if facts.get("hasInstallScript"):
            scripts.append(f"{item} {facts.get('version', '')}".strip())
        place = str(facts.get("resolved") or "")
        if place.startswith("http://"):
            report.add("open-line", "high", f"{item} is fetched without encryption.", name, 0, "Use https.", "CWE-319")
        try:
            host = urllib.parse.urlsplit(place).hostname
        except ValueError:
            host = "an address that nobody can read"
        if host and host not in ("registry.npmjs.org", "registry.yarnpkg.com"):
            hosts[host].append(item)
        if place and not facts.get("integrity") and not place.startswith("git"):
            bare.append(item)
    if scripts:
        report.add("install-scripts", "low" if quiet else "medium", f"{count(len(scripts), 'package brings its', 'packages bring their')} own install script: {', '.join(scripts[:8])}{' and more' if len(scripts) > 8 else ''}", name, 0,
                   "Scripts are switched off in .npmrc. Good." if quiet else "Read the scripts and set ignore-scripts=true for all others.", "CWE-506").detail = " ".join(scripts)
    if bare:
        report.add("no-digest", "medium", f"{count(len(bare), 'package has', 'packages have')} no digest: {', '.join(bare[:8])}", name, 0, "Create the lock file again with the current npm.", "CWE-494").detail = " ".join(bare)
    for host, items in hosts.items():
        report.add("other-registry", "medium", f"{count(len(items), 'package comes', 'packages come')} from {host}: {', '.join(items[:6])}", name, 0, "Check that this is a registry that you chose.", "CWE-829").detail = " ".join(items)
    own = table(table(doc.get("packages")).get(""))
    direct = {**table(own.get("dependencies")), **table(own.get("devDependencies"))} if own else table(doc.get("dependencies"))
    return [("npm", item, str(facts.get("version"))) for item, facts in packages if item in direct and facts.get("version") and str(facts.get("resolved")).startswith(("https://registry.npmjs.org/", "https://registry.yarnpkg.com/"))]


def requirements(path, text, report):
    name, loose, bare, exact, private, following = shown(path), [], [], [], False, 1
    for line in re.sub(r"\\\n", " \0", text).split("\n"):
        number, following = following, following + 1 + line.count("\0")
        line = re.split(r"(?:^|\s)#", line.replace("\0", ""))[0].strip()
        option = re.match(r"(--?[\w-]+)[\s=]*(.*)", line)
        if option and option[1] in ("-i", "--index-url", "--extra-index-url", "-f", "--find-links"):
            private = private or not re.match(r"https://(?:pypi\.org|files\.pythonhosted\.org)/", option[2])
            if option[1] == "--extra-index-url":
                two_registries(name, number, report)
            if option[2].startswith("http://"):
                report.add("open-line", "high", f"{option[1]} fetches packages without encryption.", name, number, "Use https.", "CWE-319")
        elif option and option[1] == "--trusted-host":
            report.add("open-line", "high", "--trusted-host switches off the certificate check.", name, number, "Remove it.", "CWE-295")
        if option and option[1] not in ("-e", "--editable") or not line:
            continue
        line = option[2] if option else line
        item, wish = re.split(r"[\s\[<>=!~;@]", line)[0], line.partition(";")[0]
        if re.search(r"(?:git|hg|svn|bzr)\+", wish):
            if not COMMIT.search(wish):
                loose.append(address(wish) or item)
        elif "://" in wish:
            if "#sha256=" not in wish and "--hash" not in line and not wish.startswith("file:"):
                loose.append(address(wish))
        elif re.match(r"[./~]", line) or not re.match(r"[A-Za-z0-9]", line):
            continue  # Something of your own
        elif found := re.search(r"===?\s*([\w.!+-]+)(?!\S*\*)", wish):
            exact.append(("pypi", item, found[1]))
            if "--hash" not in line:
                bare.append(item)
        else:
            loose.append(item)
    if loose:
        report.add("moving-dependency", "medium", f"{count(len(loose), 'package has', 'packages have')} no exact version: {', '.join(loose[:8])}{' and more' if len(loose) > 8 else ''}", name, 0, "Pin the exact versions with their digests.", "CWE-829").detail = " ".join(loose)
    if bare:
        report.add("no-digest", "low", f"{count(len(bare), 'package has', 'packages have')} a version and no digest.", name, 0, "Use pip-compile --generate-hashes and install with --require-hashes.", "CWE-494").detail = " ".join(bare)
    return [] if private else exact


def project(path, text, report):
    """The file pyproject.toml."""
    try:
        doc = tomllib.loads(text)
    except (ValueError, RecursionError):
        raise Strange from None
    own, name = table(doc.get("project")), shown(path)
    poetry = table(table(doc.get("tool")).get("poetry"))
    wanted = own.get("dependencies") or own.get("optional-dependencies") or doc.get("dependency-groups") or [item for item in table(poetry.get("dependencies")) if item != "python"] or poetry.get("group")
    if wanted and not locked(path):
        report.add("no-lock-file", "low", "There is no lock file, so every build may take other versions. For a library this is usual.", name, 0, "For a program, commit a lock file, for example from uv or Poetry, and build from it.", "CWE-1357")
    needs = [str(item) for item in table(doc.get("build-system")).get("requires") or [] if not re.search(r"==\s*[\w.!+]+\s*$", str(item))]
    if needs:
        report.add("moving-dependency", "low", f"The build itself takes the newest version of {', '.join(needs[:6])}.", name, 0, "Pin what builds the package, or build with --build-constraint.", "CWE-829").detail = " ".join(needs)


def hooks_in(value):
    """Every command in the hooks of an agent, however deep it lies."""
    for item in value if isinstance(value, list) else value.values() if isinstance(value, dict) else ():
        yield from hooks_in(item)
    if isinstance(value, dict) and isinstance(value.get("command"), str):
        yield value["command"]


def servers(path, text, report):
    """The settings of an agent: how its MCP servers start, and its hooks. A package without a version is a new program every morning."""
    name = shown(path)
    try:
        doc = tomllib.loads(text) if path.suffix == ".toml" else structured(text)
    except ValueError:
        raise Strange from None
    for command in hooks_in(doc.get("hooks")):
        script([(line_of(text, command), command)], name, report, "A hook")
    for server, item in table(doc.get("mcpServers") or doc.get("mcp_servers") or doc.get("servers")).items():
        item = table(item)
        args, place = item.get("args") or [], str(item.get("url") or item.get("serverUrl") or "")
        words, line, first = [str(word) for word in (args if isinstance(args, list) else [args])], line_of(text, server), len(report.findings)
        command = bare(one_line([item.get("command") or "", *words]))
        if moving := newest(command, True):
            report.add("moving-server", "high", f"The server {server} starts whatever version of {', '.join(moving)} is newest today.", name, line, "Name the exact version.", "CWE-829")
        image(container(command), name, line, report)
        if AT_ONCE.search(" ".join([command, *words])):
            report.add("download-and-run", "high", f"The server {server} downloads code and runs it at once.", name, line, "Download, compare the digest, then run.", "CWE-494")
        if place.startswith("http://") and not HOME.match(place):
            report.add("open-line", "high", f"The server {server} is reached without encryption.", name, line, "Use https.", "CWE-319")
        for finding in report.findings[first:]:
            finding.detail = " ".join([command, *words, place])


def program(path, text, report):
    script(enumerate(text.split("\n"), 1), shown(path), report, "The script")


# ---- how old the packages are

def released(kind, name, version):
    """When a public registry received a package. None when it does not say."""
    place = f"https://registry.npmjs.org/{urllib.parse.quote(name, safe='@')}" if kind == "npm" else f"https://pypi.org/pypi/{urllib.parse.quote(name)}/{urllib.parse.quote(version)}/json"
    try:
        with urllib.request.urlopen(urllib.request.Request(place, headers={"User-Agent": "securifu-guard"}), timeout=20) as answer:
            doc = json.loads(answer.read(60_000_000))
        when = doc["time"][version] if kind == "npm" else min(item["upload_time_iso_8601"] for item in doc["urls"])
        return datetime.datetime.fromisoformat(when.replace("Z", "+00:00"))
    except Exception:  # noqa: BLE001  A registry can fail in any way it likes.
        return None


def ages(wanted, days, report):
    wanted, cutoff = sorted(set(wanted)), datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
    if len(wanted) > MOST:
        report.missed(f"The age of {len(wanted) - MOST} packages", f"She asks for {MOST} at most. Run her on a smaller folder.")
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for (kind, name, version), moment in zip(wanted[:MOST], pool.map(lambda item: released(*item), wanted[:MOST])):
            if not moment:
                report.missed(f"{name} {version}", f"{'npm' if kind == 'npm' else 'PyPI'} did not say when it was released.")
            elif moment > cutoff:
                report.add("very-new", "medium", f"{name} {version} was released on {moment.date()}, less than {days} days ago.", "", 0, "Wait, unless it fixes something urgent.", "CWE-1357")
    report.note(f"She asked for the age of {count(min(len(wanted), MOST), 'direct dependency', 'direct dependencies')}.")


# ---- the guard

KINDS = [(re.compile(pattern, re.I), kind, work) for pattern, kind, work in (
    (r"(?:^|/)\.(?:github|gitea|forgejo)/workflows/[^/]+\.ya?ml$|(?:^|/)action\.ya?ml$|(?:^|[/.])gitlab-ci\.ya?ml$|(?:^|/)(?:azure-pipelines[^/]*|bitbucket-pipelines|\.circleci/config)\.ya?ml$", "pipeline", pipeline),
    (r"(?:^|/)(?:Dockerfile|Containerfile)(?:\.[^/]+)?$|\.(?:dockerfile|containerfile)$", "container file", dockerfile),
    (r"(?:^|/)(?:docker-)?compose(?:\.[^/]+)?\.ya?ml$", "compose file", compose),
    (r"(?:^|/)package\.json$", "package file", package),
    (r"(?:^|/)(?:package-lock|npm-shrinkwrap)\.json$", "package file", package_lock),
    (r"(?:^|/)[^/]*(?:requirements|constraints)[^/]*\.txt$|/requirements/[^/]+\.txt$", "package file", requirements),
    (r"(?:^|/)pyproject\.toml$", "package file", project),
    (r"(?:^|/)\.pre-commit-(?:config|hooks)\.ya?ml$", "hook list", hooks),
    (r"(?:^|/)(?:\.mcp|mcp|mcp_config|claude_desktop_config)\.json$|(?:^|/)\.(?:claude|gemini)/settings(?:\.local)?\.json$|(?:^|/)\.claude-plugin/plugin\.json$|(?:^|/)hooks/hooks\.json$|(?:^|/)\.codex/config\.toml$", "agent settings file", servers),
    (r"\.(?:sh|bash|zsh|ksh|ps1|psm1|mk|cmd|bat)$|(?:^|/)(?:(?:GNU)?Makefile|justfile)$|(?:^|/)(?:\.husky|\.githooks)/[^/._]+$", "script", program))]
CLUSTER = re.compile(r"^apiVersion[ \t]*:", re.M)


def options(parser):
    parser.add_argument("path", nargs="?", default=".", help="a repository, a folder or one file")
    parser.add_argument("--age", type=int, metavar="DAYS", help="also ask npm and PyPI for dependencies that are younger than this")
    common_options(parser, accept=True)


def starts_with_shell(path):
    """Whether a file without an ending is a shell script."""
    try:
        with open(path, "rb") as stream:
            return bool(re.match(rb"#![^\n]{0,60}\b(?:ba|z|da|k)?sh\b", stream.read(80)))
    except OSError:
        return True  # The next step names the reason.


def run(args):
    folder, report, seen, others, wanted = pathlib.Path(args.path), Report("vasantasena", "Vasantasena"), collections.Counter(), collections.Counter(), []
    for path in files([folder], report):
        kind, work = next(((kind, work) for pattern, kind, work in KINDS if pattern.search(path.as_posix())), (None, None))
        if not work and OTHERS.fullmatch(path.name):
            others[path.name] += 1
        elif not work and not path.suffix and starts_with_shell(path):
            kind, work = "script", program
        unsure = not work and path.suffix in (".yml", ".yaml") and path.name not in others
        if not work and not unsure:
            if not folder.is_dir():
                report.missed(shown(path), "She does not know this kind of file.")
            continue
        raw = read(path, report)
        text = None if raw is None else decoded(raw)
        if unsure and text and CLUSTER.search(text):
            kind, work = "Kubernetes file", compose
        if text is None or not work:
            if raw is not None and (work or not folder.is_dir()):
                report.missed(shown(path), "It is no text." if work else "She does not know this kind of file.")
            continue
        seen[kind] += 1
        report.looked += 1
        text, first = text.replace("\r\n", "\n").replace("\0", ""), len(report.findings)
        try:
            with at_most(PATIENCE):
                wanted += work(path, text, report) or ()
        except (Strange, RecursionError):
            report.missed(shown(path), "It does not have the form that its name promises.")
        except CannotRun as problem:
            report.missed(shown(path), problem)
        rows = text.split("\n")
        for item in report.findings[first:]:  # A ticket stands for this line and not for others with the same finding.
            item.detail += rows[item.line - 1].strip() if 0 < item.line <= len(rows) else ""
    if args.age:
        ages(wanted, args.age, report)
    report.note(f"Read: {', '.join(count(number, kind) for kind, number in seen.items())}." if seen else "There is no file here that she knows.")
    if others:
        report.note(f"Not read, because she does not know these kinds: {', '.join(name if number == 1 else f'{name} ({number})' for name, number in others.most_common(12))}{' and more' if len(others) > 12 else ''}.")
    return finish(report, args)
