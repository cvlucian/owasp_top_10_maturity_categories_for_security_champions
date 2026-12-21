"""Validate the public release using only Python's standard library."""
from collections import Counter
import argparse
import json
from pathlib import Path
import re
from urllib.parse import urlsplit, unquote
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "data/catalogue.json").read_text(encoding="utf-8"))
DOC = ROOT / "docs/exercises.md"
APP = ROOT / "downloads/Security_Champions_2.0.html"
BOOK = ROOT / "downloads/Security_Champions_2.0.xlsx"
REFS = DATA["references"]
EX = DATA["exercises"]
AREAS = {a["id"]: a for a in DATA["areas"]}
DOMAINS = {a["id"]: a for a in DATA["domains"]}
IDS = {e["id"] for e in EX}
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
PATTERN = r'(<script id="catalogue" type="application/json">\n).*?(\n</script>)'


def check(ok, message):
    if not ok:
        raise ValueError(message)


def catalogue():
    check(len(EX) == len(IDS) == 60, "Exercise count or duplicate ID")
    check(len(DOMAINS) == len(AREAS) == 10, "Area or domain count")
    check(len(DATA["routes"]) == 6 and len(DATA["cases"]) == 6, "Plan or case count")
    for field, choices in (("area", AREAS), ("domain", DOMAINS)):
        hits = Counter((row[field], row["level"]) for row in EX)
        expected = {(k, lv): 2 for k in choices for lv in (1, 2, 3)}
        check(hits == expected, "Uneven coverage by " + field)
    for i, ex in enumerate(EX):
        code = ex["id"]
        check(code == f'{list(DOMAINS)[i // 6]}-{i % 6 + 1:02}', "Order mismatch " + code)
        check(ex["level"] == 1 + i % 6 // 2, "Unexpected level " + code)
        check(all(ex[k].strip() for k in ("title", "work", "test", "criterion", "evidence")), code)
        check(ex["refs"] and all(re.sub(r"\d+$", "", r) in REFS for r in ex["refs"]), "Reference " + code)
    for route in DATA["routes"]:
        check(len(route["ids"]) == len(set(route["ids"])) == 8, "Plan must have eight checks")
        check(set(route["ids"]) <= IDS, "Unknown test in " + route["id"])
    for c in DATA["cases"]:
        check(c["exercise"] in IDS and len(c["options"]) == 3 and c["answer"] in range(3), c["title"])
        check(c["why"] and c["action"] and len(c["rows"]) == 4, "Incomplete evidence")
    for ref in REFS.values():
        check(ref["url"].startswith("https://"), "Source must use HTTPS")


def markdown():
    lines = ["# Field exercises", "", "[Project home](../README.md) · [Review rules](scoring.md) · [Reference key](references.md)", "",
             "Choose an eight-check starting plan or browse by domain. Each entry names the Champion’s work and the product outcome separately. Use approved synthetic fixtures. For M2, demonstrate the earlier skill and compare a changed condition. For M3, add a second team’s independent replay and reconcile any disagreements.", "",
             " · ".join(f'[{v["name"]}](#domain-{k.lower()})' for k, v in DOMAINS.items()), ""]
    for s in DATA["routes"]:
        checks = " · ".join(f"[{key}](#{key.lower()})" for key in s["ids"])
        lines.extend(["## " + s["id"], "", s["trigger"], "", checks, ""])
    for key, domain in DOMAINS.items():
        lines.extend(["## Domain " + key, "", f'**{domain["name"]}** · {domain["question"]}', "",
                      f'Suggested owner — {domain["owner"]}.', ""])
        for e in (t for t in EX if t["domain"] == key):
            lines.extend(["### " + e["id"], "", f'**{e["title"]}** · {AREAS[e["area"]]["name"]} · M{e["level"]}', "",
                          e["work"], "", f'- **Test.** {e["test"]}', f'- **Pass condition.** {e["criterion"]}',
                          f'- **Evidence.** {e["evidence"]}', "- [References](references.md) — " + ", ".join(e["refs"]), ""])
        lines.extend(["[Back to the plans](#field-exercises)", ""])
    return "\n".join(lines)


def verify_docs(refresh):
    app = APP.read_text(encoding="utf-8")
    found = re.search(PATTERN, app, flags=re.S)
    check(found, "Missing planner catalogue")
    if refresh:
        payload = json.dumps(DATA, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
        app = app[:found.end(1)] + payload + app[found.start(2):]
        APP.write_text(app, encoding="utf-8")
        DOC.write_text(markdown(), encoding="utf-8")
    embedded = re.search(PATTERN, app, flags=re.S)
    check(json.loads(app[embedded.end(1):embedded.start(2)]) == DATA, "Refresh the HTML")
    check(DOC.read_text(encoding="utf-8") == markdown(), "Refresh the exercise guide")
    check("connect-src 'none'" in app and '<script src=' not in app, "Review offline resources")
    check(not re.search(r"\b(fetch|XMLHttpRequest|sendBeacon|localStorage|sessionStorage)\b", app), "Review external or stored data")
    for file in list(ROOT.glob("*.md")) + list((ROOT / "docs").glob("*.md")):
        for href in re.findall(r'\]\(([^)]+)\)', file.read_text(encoding="utf-8")):
            link = urlsplit(href)
            if link.scheme == "https":
                continue
            target = (file.parent / unquote(link.path)).resolve() if link.path else file
            check(target.is_relative_to(ROOT) and target.is_file(), f"Broken local link {href} in {file.name}")
            if link.fragment and target == DOC:
                titles = re.findall(r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.M)
                check(link.fragment in (t.lower().replace(" ", "-") for t in titles), "Broken anchor " + href)
    sources = (ROOT / "docs/references.md").read_text(encoding="utf-8")
    for k, ref in REFS.items():
        check(ref["url"] in sources, "Reference missing from documentation " + k)


def verify_book():
    with ZipFile(BOOK) as z:
        check(not z.testzip(), "Invalid workbook container")
        check(not any(re.search(r"vbaProject|externalLinks|embeddings|activeX|comments", k, re.I) for k in z.namelist()), "Unexpected workbook part")
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        tabs = {}
        for i, sh in enumerate(wb.find(NS + "sheets"), 1):
            doc = ET.fromstring(z.read(f"xl/worksheets/sheet{i}.xml"))
            check(sh.get("state", "visible") == "visible", "Review hidden sheet")
            check(not any(c.get("t") == "e" for c in doc.iter(NS + "c")), "Cached error " + sh.get("name"))
            tabs[sh.get("name")] = {c.get("r"):c.findtext(NS+"v") for c in doc.iter(NS+"c")}
        check(len(tabs) == 12, "Missing sheet")
        for n, e in enumerate(EX, 8):
            values = [e["id"], e["area"] + str(e["level"]), e["title"] + "  •  " + e["work"],
                      e["test"], e["criterion"], e["evidence"], ", ".join(e["refs"])]
            check([tabs["Exercises"].get(f"{c}{n}") for c in "BCDEFGH"] == values, "Workbook differs at " + e["id"])
            check(tabs["Runs"][f"B{n}"] == e["id"] and tabs["Runs"][f"C{n}"] == e["domain"], "Check Runs")
        for i, route in enumerate(DATA["routes"], 12):
            check([tabs["Plan"][f"{c}{i}"] for c in "DEFGHIJK"] == route["ids"], "Plan drift")
        for s, cols, first, last in [("Team","BC",8,27), ("Claims","BCDEFGHIJ",8,157), ("Runs","DEFGHIKLMNR",8,67),
                                      ("Scorecard","C",5,5), ("Setup","C",6,7)]:
            check(all(not tabs[s].get(f"{c}{r}") for c in cols for r in range(first,last+1)), "Remove private entries from " + s)
        check(tabs["Setup"]["C19"] == "30" and tabs["Assurance"]["H24"] == "60", "Check initial results")
        urls = {r.get("Target") for name in z.namelist() if name.endswith(".rels")
                for r in ET.fromstring(z.read(name)) if r.get("TargetMode") == "External"}
        check(urls == {r["url"] for r in REFS.values()}, "Unexpected hyperlink destination")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--refresh", action="store_true", help="Rebuild exercise Markdown and refresh embedded planner data")
    args = p.parse_args()
    catalogue()
    verify_docs(args.refresh)
    verify_book()
    print("Checked 60 exercises, six plans, six cases, local links, source key, planner data and the blank workbook.")
