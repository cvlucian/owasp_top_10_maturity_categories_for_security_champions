"""What the guards share: findings, reports and careful output."""

import dataclasses
import json
import os
import pathlib
import sys

LEVELS = {"low": 1, "medium": 2, "high": 3}
SARIF_LEVEL = {"low": "note", "medium": "warning", "high": "error"}
SKIP = {".git", ".hg", ".svn", "node_modules", ".venv", "venv", "__pycache__", ".tox", ".mypy_cache", ".pytest_cache", "dist-packages", "site-packages", ".terraform"}


class CannotRun(Exception):
    """The guard cannot do its work. Exit code 2."""


@dataclasses.dataclass
class Finding:
    rule: str
    level: str
    text: str
    where: str = ""
    line: int = 0
    fix: str = ""
    cwe: str = ""

    def place(self):
        return f"{self.where}:{self.line}" if self.line else self.where


def plain(text, limit=160):
    """Make text safe for a terminal and a log: no control or invisible characters, and not too long."""
    out = "".join(c if c.isprintable() else f"\\u{{{ord(c):x}}}" for c in str(text).replace("\n", " ").replace("\t", " "))
    out = " ".join(out.split())
    return out if len(out) <= limit else out[: limit - 1] + "…"


class Report:
    def __init__(self, guard, name):
        self.guard, self.name, self.findings, self.notes, self.looked = guard, name, [], [], 0

    def add(self, rule, level, text, where="", line=0, fix="", cwe=""):
        self.findings.append(Finding(rule, level, plain(text, 300), plain(where, 300), line, plain(fix, 300), cwe))

    def note(self, text):
        self.notes.append(plain(text, 400))

    def worst(self):
        return max((LEVELS[f.level] for f in self.findings), default=0)

    def code(self, fail_on="medium"):
        return int(fail_on != "never" and self.worst() >= LEVELS[fail_on])

    def text(self):
        order = sorted(self.findings, key=lambda f: (-LEVELS[f.level], f.where, f.line))
        lines = [f"{self.name} looked at {self.looked} item{'' if self.looked == 1 else 's'} and found {len(order)}."]
        for item in order:
            lines.append(f"\n[{item.level}] {item.place() or self.guard}\n  {item.text}")
            if item.fix:
                lines.append(f"  Do this: {item.fix}")
        lines += [f"\nNote: {note}" for note in self.notes]
        return "\n".join(lines) + "\n"

    def json(self):
        return json.dumps({"guard": self.guard, "looked": self.looked, "findings": [dataclasses.asdict(f) for f in self.findings], "notes": self.notes},
                          ensure_ascii=False, indent=2) + "\n"

    def sarif(self):
        rules = {}
        for item in self.findings:
            rules.setdefault(item.rule, {"id": item.rule, "shortDescription": {"text": item.rule.replace("-", " ")},
                                         "properties": {"tags": ["security"] + ([f"external/cwe/{item.cwe.lower()}"] if item.cwe else [])}})
        results = []
        for item in self.findings:
            result = {"ruleId": item.rule, "level": SARIF_LEVEL[item.level], "message": {"text": item.text + (f" Do this: {item.fix}" if item.fix else "")}}
            if item.where:
                place = {"artifactLocation": {"uri": item.where.replace(os.sep, "/")}}
                if item.line:
                    place["region"] = {"startLine": item.line}
                result["locations"] = [{"physicalLocation": place}]
            results.append(result)
        return json.dumps({"$schema": "https://json.schemastore.org/sarif-2.1.0.json", "version": "2.1.0", "runs": [{
            "tool": {"driver": {"name": f"securifu-{self.guard}", "informationUri": "https://securi.foo/guards", "rules": list(rules.values())}},
            "results": results}]}, ensure_ascii=False, indent=2) + "\n"

    def show(self, kind="text"):
        return {"text": self.text, "json": self.json, "sarif": self.sarif}[kind]()


def files(paths, limit=5_000_000, skip=()):
    """Walk files in a stable order. Links are not followed, so a link cannot lead us out of the folder."""
    for start in paths:
        start = pathlib.Path(start)
        if start.is_file() and not start.is_symlink():
            yield start
            continue
        if not start.is_dir():
            raise CannotRun(f"{start} does not exist.")
        for folder, folders, names in os.walk(start, followlinks=False):
            folders[:] = sorted(f for f in folders if f not in SKIP and f not in skip)
            for name in sorted(names):
                path = pathlib.Path(folder, name)
                try:
                    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
                        continue
                except OSError:
                    continue
                yield path


def read_text(path):
    """Text of a file, or None when it is binary."""
    try:
        raw = pathlib.Path(path).read_bytes()
    except OSError:
        return None
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", "replace")
    if b"\0" in raw[:4096]:
        return None
    return raw.decode("utf-8", "replace")


def shown(path):
    """A path relative to the current folder when that is shorter."""
    try:
        return str(pathlib.Path(path).resolve().relative_to(pathlib.Path.cwd()))
    except ValueError:
        return str(path)


def common_options(parser, fail_on="medium"):
    parser.add_argument("--format", choices=("text", "json", "sarif"), default="text", help="how to print the report")
    parser.add_argument("--fail-on", choices=("low", "medium", "high", "never"), default=fail_on, help="the lowest level that gives exit code 1")


def finish(report, args):
    sys.stdout.write(report.show(args.format))
    return report.code(args.fail_on)
