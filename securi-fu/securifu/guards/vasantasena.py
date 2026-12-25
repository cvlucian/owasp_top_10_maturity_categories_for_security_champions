"""Vasantasena lists everything in a build that can change without you.

She reads workflows, Dockerfiles, lock files, requirement files and the start commands of MCP servers.
With `--age` she also asks the public registries how old your direct dependencies are.
"""

import datetime
import json
import pathlib
import re
import urllib.parse
import urllib.request

from .common import Report, common_options, count, decoded, files, finish, read, shown

COMMIT = re.compile(r"^[0-9a-f]{40}$")
PIPE = re.compile(r"\b(?:curl|wget|iwr|Invoke-WebRequest)\b[^|\n;]{0,300}\|\s*(?:sudo\s+(?:-\w+\s+)*)?(?:env\s+)?(?:\S*/)?(?:ba|z|da|k)?sh\b|\b(?:ba|z)?sh\s+(?:-c\s+)?[\"']?(?:<\(|\$\()\s*(?:curl|wget)\b|\b(?:curl|wget)\b[^|\n]{0,300}\|\s*(?:sudo\s+)?(?:python3?|node|perl|ruby|iex)\b", re.I)
OUTSIDE = re.compile(r"\$\{\{[^}]*\bgithub\.(?:event\.(?:issue|pull_request|comment|review|review_comment|discussion|head_commit|commits|pages|workflow_run)[\w.\[\]*]*\.(?:title|body|message|name|email|ref|label|default_branch|page_name|display_title|head_branch)|head_ref)\b[^}]*\}\}")
OFFICIAL = ("actions/", "github/")


def workflow(path, text, report):
    name, lines = shown(path), text.splitlines()
    run_indent, public_code = None, False
    for number, line in enumerate(lines, 1):
        bare = line.split(" #")[0].rstrip()
        indent = len(line) - len(line.lstrip())
        if not bare.strip() or bare.lstrip().startswith("#"):
            continue
        if run_indent is not None and indent <= run_indent:
            run_indent = None
        uses = re.match(r"\s*(?:-\s*)?uses\s*:\s*[\"']?([^\s\"'#]+)", bare)
        if uses:
            target = uses.group(1)
            if target.startswith("docker://"):
                if "@sha256:" not in target:
                    report.add("moving-image", "medium", f"{target} can point to another image tomorrow.", name, number, "Add the digest: @sha256:…", "CWE-829")
            elif not target.startswith("./"):
                action, _, ref = target.partition("@")
                if not COMMIT.match(ref):
                    level = "low" if action.startswith(OFFICIAL) else "medium"
                    report.add("moving-action", level, f"{action}@{ref or 'nothing'} is a name that its owner can move to other code.", name, number, "Pin the full commit id and keep the version as a comment.", "CWE-829")
        if re.match(r"\s*(?:-\s*)?run\s*:", bare):
            run_indent = indent
        inside = run_indent is not None
        if inside and OUTSIDE.search(bare):
            report.add("outside-text-in-script", "high", "Text that a stranger can write goes straight into a script.", name, number, "Put it into an environment variable and quote it in the script.", "CWE-94")
        if inside and PIPE.search(bare):
            report.add("download-and-run", "high", "The step downloads code and runs it at once.", name, number, "Download, compare the digest, then run.", "CWE-494")
        if re.search(r"permissions\s*:\s*write-all", bare):
            report.add("all-permissions", "high", "The workflow token may change everything in the repository.", name, number, "List the few permissions that the job needs.", "CWE-250")
        if re.search(r"secrets\s*:\s*inherit", bare):
            report.add("all-secrets", "medium", "Every secret is handed to another workflow.", name, number, "Pass only the secrets that it needs.", "CWE-250")
        if re.search(r"\bpull_request_target\b", bare):
            public_code = number
    if public_code and re.search(r"ref\s*:\s*\$\{\{[^}]*(?:pull_request\.head|head_ref|head\.sha|merge_commit_sha)", text):
        report.add("stranger-code-with-secrets", "high", "pull_request_target checks out code from a stranger while it holds the repository's secrets.", name, public_code, "Use pull_request, or do not check out the stranger's code.", "CWE-829")
    if not re.search(r"^permissions\s*:", text, re.M) and re.search(r"^jobs\s*:", text, re.M) and not re.search(r"^\s{4}permissions\s*:", text, re.M):
        report.add("default-permissions", "low", "The workflow does not say what its token may do.", name, 1, "Add permissions: contents: read at the top.", "CWE-250")


def dockerfile(path, text, report):
    name, stages = shown(path), set()
    for number, line in enumerate(text.splitlines(), 1):
        start = re.match(r"\s*FROM\s+(?:--platform=\S+\s+)?(\S+)(?:\s+AS\s+(\S+))?", line, re.I)
        if start:
            image, stage = start.group(1), start.group(2)
            if image.lower() not in stages and image.lower() != "scratch" and "@sha256:" not in image and not image.startswith("$"):
                tag = image.rpartition("/")[2].partition(":")[2]
                level = "medium" if tag in ("", "latest") else "low"
                report.add("moving-image", level, f"{image} can point to another image tomorrow.", name, number, "Add the digest: @sha256:…", "CWE-829")
            if stage:
                stages.add(stage.lower())
        if re.match(r"\s*ADD\s+(?:--\S+\s+)*https?://", line, re.I) and "--checksum" not in line:
            report.add("unchecked-download", "medium", "ADD fetches a file and does not check it.", name, number, "Add --checksum=sha256:…", "CWE-494")
        if PIPE.search(line):
            report.add("download-and-run", "high", "The build downloads code and runs it at once.", name, number, "Download, compare the digest, then run.", "CWE-494")


def npm(path, text, report):
    name = shown(path)
    try:
        doc = json.loads(text)
    except ValueError:
        report.add("cannot-read", "low", "This file is not valid JSON.", name)
        return
    if path.name == "package.json":
        folder = path.parent
        if any(doc.get(key) for key in ("dependencies", "devDependencies")) and not any((folder / lock).exists() for lock in ("package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "bun.lock", "bun.lockb")) \
                and not any((parent / "package-lock.json").exists() or (parent / "pnpm-lock.yaml").exists() or (parent / "yarn.lock").exists() for parent in list(folder.parents)[:4]):
            report.add("no-lock-file", "medium", "There is no lock file, so every build may take other versions.", name, 0, "Commit a lock file and build with npm ci.", "CWE-1357")
        for key in ("dependencies", "devDependencies", "optionalDependencies"):
            for package, version in (doc.get(key) or {}).items():
                if isinstance(version, str) and re.match(r"(?:git\+|https?:|github:|git:)", version) and not re.search(r"#[0-9a-f]{40}$", version):
                    report.add("moving-dependency", "medium", f"{package} comes from an address that can change.", name, 0, "Pin the full commit id.", "CWE-829")
        for hook in ("preinstall", "install", "postinstall", "prepare"):
            if hook in (doc.get("scripts") or {}) and PIPE.search(str(doc["scripts"][hook])):
                report.add("download-and-run", "high", f"The {hook} script downloads code and runs it.", name, 0, "Remove the download from the install step.", "CWE-494")
        return
    quiet = (path.parent / ".npmrc").exists() and re.search(r"^\s*ignore-scripts\s*=\s*true", (path.parent / ".npmrc").read_text("utf-8", "replace"), re.M)
    scripts, bare, hosts = [], [], {}
    for place, item in (doc.get("packages") or {}).items():
        if not place or item.get("link") or "node_modules/" not in place:
            continue
        package = place.rpartition("node_modules/")[2]
        if item.get("hasInstallScript"):
            scripts.append(f"{package} {item.get('version', '')}".strip())
        address = item.get("resolved") or ""
        if address.startswith("http://"):
            report.add("open-line", "high", f"{package} is fetched without encryption.", name, 0, "Use https.", "CWE-319")
        host = urllib.parse.urlsplit(address).hostname
        if host and host not in ("registry.npmjs.org", "registry.yarnpkg.com"):
            hosts.setdefault(host, []).append(package)
        if address and not item.get("integrity") and not address.startswith("git"):
            bare.append(package)
    if scripts:
        report.add("install-scripts", "low" if quiet else "medium", f"{count(len(scripts), 'package brings its', 'packages bring their')} own install script: {', '.join(scripts[:8])}{' and more' if len(scripts) > 8 else ''}", name, 0,
                   "Read the scripts and set ignore-scripts=true for all others." if not quiet else "Scripts are switched off in .npmrc. Good.", "CWE-506")
    if bare:
        report.add("no-digest", "medium", f"{count(len(bare), 'package has', 'packages have')} no digest: {', '.join(bare[:8])}", name, 0, "Create the lock file again with the current npm.", "CWE-494")
    for host, packages in hosts.items():
        report.add("other-registry", "medium", f"{count(len(packages), 'package comes', 'packages come')} from {host}: {', '.join(packages[:6])}", name, 0, "Check that this is a registry that you chose.", "CWE-829")


def requirements(path, text, report):
    name, joined = shown(path), re.sub(r"\\\n", " ", text)
    if re.search(r"^\s*--extra-index-url", text, re.M):
        report.add("two-registries", "high", "With --extra-index-url the highest version wins, whichever registry it comes from.", name, 0, "Use one --index-url that serves both kinds of packages.", "CWE-427")
    if re.search(r"^\s*--trusted-host", text, re.M):
        report.add("open-line", "high", "--trusted-host switches off the certificate check.", name, 0, "Remove it.", "CWE-295")
    loose, plain_ = [], []
    for line in joined.splitlines():
        line = line.split(" #")[0].strip()
        if not line or line.startswith(("#", "-")):
            continue
        package = re.split(r"[\s\[<>=!~;@]", line)[0]
        if re.search(r"git\+", line):
            if not re.search(r"@[0-9a-f]{40}\b", line):
                loose.append(package)
        elif "===" not in line and not re.search(r"==\s*[\w.!+]+(?![\w.*])", line) and "@" not in line:
            loose.append(package)
        elif "--hash" not in line:
            plain_.append(package)
    if loose:
        report.add("moving-dependency", "medium", f"{count(len(loose), 'package has', 'packages have')} no exact version: {', '.join(loose[:8])}", name, 0, "Pin the exact versions with their digests.", "CWE-829")
    if plain_:
        report.add("no-digest", "low", f"{count(len(plain_), 'package has', 'packages have')} a version and no digest.", name, 0, "Use pip-compile --generate-hashes and install with --require-hashes.", "CWE-494")


def servers(path, text, report):
    """Start commands of MCP servers: a package without a version is a new program every morning."""
    name = shown(path)
    try:
        doc = json.loads(re.sub(r"^\s*//.*$", "", text, flags=re.M))
    except ValueError:
        return
    entries = doc.get("mcpServers") or doc.get("servers") or {}
    for server, item in entries.items() if isinstance(entries, dict) else ():
        if not isinstance(item, dict):
            continue
        command, args = str(item.get("command", "")).rpartition("/")[2], [str(a) for a in item.get("args") or []]
        if command in ("npx", "bunx", "pnpm", "yarn", "uvx", "pipx"):
            package = next((a for a in args if not a.startswith("-") and a not in ("dlx", "run", "exec")), "")
            pinned = re.search(r".@\d+\.\d+\.\d+", package) if command not in ("uvx", "pipx") else re.search(r"(?:==|@)\d+\.\d+", package + " " + " ".join(args))
            if package and not pinned:
                report.add("moving-server", "high", f"The server {server} starts whatever version of {package} is newest today.", name, 0, f"Name the exact version: {package.split('@latest')[0]}@1.2.3", "CWE-829")
        if command == "docker":
            image = next((a for a in args if "/" in a and not a.startswith("-") and "=" not in a), "")
            if image and "@sha256:" not in image:
                report.add("moving-image", "medium", f"The server {server} runs {image}, which can change.", name, 0, "Add the digest: @sha256:…", "CWE-829")
        if str(item.get("url", "")).startswith("http://") and not re.match(r"http://(?:localhost|127\.0\.0\.1|\[::1\])", item["url"]):
            report.add("open-line", "high", f"The server {server} is reached without encryption.", name, 0, "Use https.", "CWE-319")


def ages(folder, days, report):
    """Ask the public registries when each direct dependency was released."""
    cutoff, wanted = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days), []
    lock, package = folder / "package-lock.json", folder / "package.json"
    if lock.exists() and package.exists():
        direct, locked = json.loads(package.read_text("utf-8")), json.loads(lock.read_text("utf-8")).get("packages", {})
        for name in {**direct.get("dependencies", {}), **direct.get("devDependencies", {})}:
            version = locked.get(f"node_modules/{name}", {}).get("version")
            if version:
                wanted.append(("npm", name, version))
    for path in folder.glob("requirements*.txt"):
        wanted += [("pypi", m.group(1), m.group(2)) for m in re.finditer(r"^([A-Za-z0-9._-]+)(?:\[[^\]]*\])?==([\w.!+]+)", path.read_text("utf-8", "replace"), re.M)]
    for kind, name, version in wanted[:200]:
        address = f"https://registry.npmjs.org/{urllib.parse.quote(name, safe='@')}" if kind == "npm" else f"https://pypi.org/pypi/{urllib.parse.quote(name)}/{urllib.parse.quote(version)}/json"
        try:
            with urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": "securifu-guard"}), timeout=20) as answer:
                doc = json.loads(answer.read(60_000_000))
            when = doc["time"][version] if kind == "npm" else doc["urls"][0]["upload_time_iso_8601"]
        except Exception:
            report.note(f"No release date for {name} {version}.")
            continue
        report.looked += 1
        moment = datetime.datetime.fromisoformat(when.replace("Z", "+00:00"))
        if moment > cutoff:
            report.add("very-new", "medium", f"{name} {version} was released on {moment.date()}, less than {days} days ago.", "", 0, "Wait, unless it fixes something urgent.", "CWE-1357")


def options(parser):
    parser.add_argument("path", nargs="?", default=".", help="a repository or folder")
    parser.add_argument("--age", type=int, metavar="DAYS", help="also ask npm and PyPI for dependencies that are younger than this")
    common_options(parser)


def run(args):
    folder, report = pathlib.Path(args.path), Report("vasantasena", "Vasantasena")
    for path in files([folder], report):
        place, name = path.as_posix(), path.name
        job = None
        if re.search(r"(?:^|/)\.(?:github|gitea|forgejo)/workflows/[^/]+\.ya?ml$", place) or name in ("action.yml", "action.yaml"):
            job = workflow
        elif re.match(r"(?:Dockerfile|Containerfile)(?:\..+)?$", name) or name.endswith(".dockerfile"):
            job = dockerfile
        elif name in ("package.json", "package-lock.json", "npm-shrinkwrap.json"):
            job = npm
        elif re.match(r"requirements.*\.txt$", name) or re.search(r"/requirements/[^/]+\.txt$", place):
            job = requirements
        elif name in (".mcp.json", "mcp.json", "claude_desktop_config.json", "mcp_config.json"):
            job = servers
        elif name.endswith((".sh", ".bash", ".ps1")):
            job = _script
        if job:
            raw = read(path, report)
            text = None if raw is None else decoded(raw)
            if text is not None:
                report.looked += 1
                job(path, text, report)
            elif raw is not None:
                report.missed(shown(path), "It is no text.")
    if args.age:
        ages(folder, args.age, report)
    return finish(report, args)


def _script(path, text, report):
    for number, line in enumerate(text.splitlines(), 1):
        if PIPE.search(line) and not line.lstrip().startswith("#"):
            report.add("download-and-run", "medium", "The script downloads code and runs it at once.", shown(path), number, "Download, compare the digest, then run.", "CWE-494")
