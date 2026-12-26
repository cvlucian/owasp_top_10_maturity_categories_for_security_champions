"""How a teacher keeps learning.

Every teacher runs the same small loop. It reads the places on the list, looks at what players get
wrong, drafts a change to its own lesson, and has the draft checked. What happens next depends on how
much the change could break and on how much freedom a person gave this teacher:

  level 0  every change waits for a person
  level 1  headlines and the "most missed" note may go live after the checks
  level 2  names, numbers and pressure lines in the scene may go live too

Rules, reasons, lessons, questions, sources and the compliance map always wait for a named person,
whatever the level. So does everything from outside: a file that somebody changed, and a new edition
from another academy that this house follows. The loop looks at what really changed. It never trusts
what a draft says about itself. A rollback sends the teacher back to level 0.
"""

import copy
import datetime
import email.utils
import html
import json
import re
import urllib.error
import urllib.request
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree
from xml.parsers import expat

from .canon import digest, loads
from .company import HEADLINE, on_list
from .guards.common import BLANK
from .guards.titania import screen
from .house import Refused
from .keys import fingerprint
from .promptbook import QUIET, check_book, words
from .remote import Remote
from .store import new_id, now, stamp

LIMIT, ITEMS = 8_000_000, 300  # bytes, and the newest items of a feed
AGE = 60  # days
ENOUGH = 40  # plays before a miss rate says anything
FREE = {1: {"news", "missed"}, 2: {"news", "missed", "scene.slots", "scene.lure", "scene.scare"}}
IGNORED = {"edition.number", "edition.released", "edition.note", "edition.by"}
IDENTITY = ("id", "seat", "row", "course", "name", "play", "guard")  # No teacher can change these alone.
FILE, OTHER = "the file", "another academy"  # Where new words can come from. They never go live without a person, unless the owner trusts the other academy once and for all.


# ---- reading the outside world

class _SameHost(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        old, new = urlsplit(req.full_url), urlsplit(newurl)
        if new.scheme != "https" or new.hostname != old.hostname:
            raise urllib.error.URLError(f"The address has moved to {newurl[:200]}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, etag=None, modified=None, limit=LIMIT):
    """Get one listed address. HTTPS only, same host only, limited size. Returns None when nothing changed."""
    if urlsplit(url).scheme != "https":
        raise ValueError("Only https addresses are read.")
    request = urllib.request.Request(url, headers={"User-Agent": "securifu-reader/4", "Accept": "application/rss+xml, application/atom+xml, application/json, text/xml;q=0.9"})
    if etag:
        request.add_header("If-None-Match", etag)
    if modified:
        request.add_header("If-Modified-Since", modified)
    try:
        with urllib.request.build_opener(_SameHost).open(request, timeout=30) as answer:
            raw = answer.read(limit + 1)
            if len(raw) > limit:
                raise ValueError("The answer is too large.")
            return raw, answer.headers.get("ETag"), answer.headers.get("Last-Modified")
    except urllib.error.HTTPError as problem:
        if problem.code == 304:
            return None
        raise


def _plain(text, limit):
    """Text without tags and without characters that nobody sees. Some feeds escape their tags twice."""
    text = (text or "")[:20 * limit]
    for _ in range(5):
        text = html.unescape(text)
    text = BLANK.sub("", re.sub(r"<[^<>]*>", " ", text))
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())[:limit]


def _cause(problem):
    return _plain(str(getattr(problem, "reason", None) or problem) or type(problem).__name__, 300)


def _date(text):
    """A date from RSS, Atom or JSON as YYYY-MM-DD, or None."""
    text = (text or "").strip()
    match = re.match(r"(\d{4}-\d{2}-\d{2})", text)
    if match:
        return match.group(1)
    try:
        return email.utils.parsedate_to_datetime(text).date().isoformat()
    except (TypeError, ValueError, IndexError):
        return None


def _no_definitions(*_):
    raise ValueError("The feed contains definitions that feeds do not need.")


def read_feed(raw, base):
    """RSS and Atom. A feed never needs a document type, so one with it is refused, in every encoding."""
    first = expat.ParserCreate()
    first.StartDoctypeDeclHandler = _no_definitions
    first.Parse(raw, True)
    root, out = ElementTree.fromstring(raw), []
    for item in [item for place in (root, *root.iterfind("{*}channel")) for item in place]:
        if item.tag.rpartition("}")[2] not in ("item", "entry"):
            continue
        found = {"link": "", "tags": []}
        for part in item:
            name = part.tag.rpartition("}")[2]
            if name == "link":
                if part.get("rel", "alternate") == "alternate":
                    found["link"] = part.get("href") or (part.text or "").strip() or found["link"]
            elif name in ("title", "description", "summary", "pubDate", "published", "updated", "date"):
                found.setdefault(name, "".join(part.itertext()))
            elif name == "category":
                found["tags"].append(part.get("term") or part.text or "")
        out.append({"title": _plain(found.get("title"), 400), "url": urljoin(base, found["link"]),
                    "summary": _plain(found.get("description") or found.get("summary"), 1500), "tags": [_plain(t, 60) for t in found["tags"]][:20],
                    "date": _date(found.get("pubDate") or found.get("published") or found.get("updated") or found.get("date")), "cwe": []})
    return out


def read_kev(raw, base):
    """The catalogue of vulnerabilities that are known to be exploited."""
    out = []
    for item in loads(raw, LIMIT).get("vulnerabilities", []):
        name = str(item.get("cveID", ""))
        if re.fullmatch(r"CVE-\d{4}-\d{4,}", name):
            out.append({"title": _plain(f"{name}: {item.get('vulnerabilityName', '')}", 400), "url": f"https://www.cisa.gov/known-exploited-vulnerabilities-catalog?search_api_fulltext={name}",
                        "summary": _plain(item.get("shortDescription"), 1500), "tags": [], "date": _date(item.get("dateAdded")), "known": f"{item.get('vendorProject')} {item.get('product')}",
                        "cwe": [c for c in item.get("cwes") or [] if re.fullmatch(r"CWE-\d+", str(c))]})
    return out


class Growth:
    def __init__(self, store, company, book, author=None, reader=fetch, upstream=("", ""), remote=None, take=False):
        self.store, self.company, self.book, self.author, self.reader, self.upstream, self.remote, self.take = store, company, book, author, reader, upstream, remote, take
        self.clash = {}  # teacher → why the new words in its file could not be offered

    # ---- freedom

    def level(self, teacher):
        row = self.store.one("SELECT level FROM trust WHERE teacher=?", teacher)
        return row["level"] if row else 1

    def set_level(self, teacher, level, by, note=""):
        if not self.company.teacher(teacher) or level not in (0, 1, 2):
            raise Refused("Choose a teacher and a level from 0 to 2.")
        with self.store.tx() as db:
            db.execute("INSERT INTO trust VALUES(?,?,?,?) ON CONFLICT(teacher) DO UPDATE SET level=excluded.level, since=excluded.since, note=excluded.note",
                       (teacher, level, stamp(), note))
            self.store.note(None, by, "teacher.level", teacher, level=level)

    # ---- step 1: watch

    def watch(self):
        """Read every feed once. A feed that fails is noted and does not stop the others."""
        report = []
        for feed in self.company.feeds:
            old = self.store.one("SELECT * FROM feeds WHERE id=?", feed["id"])
            line = {"feed": feed["id"], "new": 0, "error": None}
            etag = modified = None
            try:
                answer = self.reader(feed["url"], old["etag"] if old else None, old["modified"] if old else None)
                if answer is None:
                    etag, modified = old["etag"], old["modified"]
                else:
                    raw, etag, modified = answer
                    items = sorted((read_kev if feed["kind"] == "kev" else read_feed)(raw, feed["url"]), key=lambda item: item["date"] or "", reverse=True)
                    line["new"] = sum(self._keep(feed, item) for item in items[:ITEMS])
            except Exception as problem:  # The outside world can fail in any way it likes.
                line["error"] = _cause(problem)
            with self.store.tx() as db:
                db.execute("""INSERT INTO feeds(id,checked,etag,modified,error,found) VALUES(?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET checked=excluded.checked,
                    etag=excluded.etag, modified=excluded.modified, error=excluded.error, found=found+excluded.found""",
                           (feed["id"], stamp(), etag, modified, line["error"], line["new"]))
            report.append(line)
        return report

    def _keep(self, feed, item):
        """Store one item if it is recent and leads to a place on our list. What gives orders is kept for people to see. No teacher reads it.
        The title and the tags of an article say more about it than its text. The name of the feed and the name of a product say nothing."""
        cutoff = (now() - datetime.timedelta(days=AGE)).date().isoformat()
        if not item["title"] or not item["date"] or not cutoff <= item["date"] <= stamp()[:10] or not on_list(item["url"], self.company.feeds):
            return 0
        if feed.get("tag") and feed["tag"].lower() not in map(str.lower, item["tags"]):
            return 0
        title, about, known = item["title"], ". ".join((item["title"], *item["tags"])), f"{feed['name']}. {item.get('known', '')}"
        if len(title) > HEADLINE:
            title = title[:HEADLINE - 1].rsplit(" ", 1)[0] + "…"
        key = digest({"url": item["url"], "title": title})[7:39]
        head = self.company.scores(about, known=known)
        body = self.company.scores(f"{about}. {item['summary']}", item["cwe"], known)
        total = {name: body[name] + 2 * head.get(name, 0) for name in body}
        best = [name for name in sorted(total, key=lambda n: -total[n]) if total[name] >= 4][:3]
        bad = self.company.headline({"date": item["date"], "source": feed["name"], "title": title, "url": item["url"]})
        bad += [found[2] for text in (item["summary"], item["title"] if title != item["title"] else "") for found in screen(text)]
        state = "strange" if bad else "new" if best else "other"
        with self.store.tx() as db:
            return db.execute("INSERT OR IGNORE INTO news(id,source,url,title,summary,published,seen,cwe,teachers,state,note) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                              (key, feed["id"], item["url"], title, item["summary"], item["date"], stamp(), json.dumps(item["cwe"]),
                               json.dumps([[name, total[name]] for name in best]), state, _plain("; ".join(bad), 300))).rowcount

    # ---- step 2: reflect

    def misses(self, teacher):
        """The record that players of the live edition miss most, if enough people have played."""
        doc = self.company.teachers[teacher]
        rows = self.store.all("SELECT record, SUM(seen) AS seen, SUM(missed) AS missed FROM misses WHERE teacher=? AND edition>=? GROUP BY record", teacher,
                              self._since(teacher, doc))
        known = [row for row in rows if row["seen"] >= ENOUGH]
        if not known:
            return None
        worst = max(known, key=lambda row: row["missed"] / row["seen"])
        share = round(100 * worst["missed"] / worst["seen"])
        return {"record": worst["record"], "share": share, "of": worst["seen"], "month": stamp()[:7]} if share >= 25 else None

    def _since(self, teacher, doc):
        """The first edition with the same scene, so that a new headline does not reset the count."""
        scene, first = digest(doc["scene"]["facts"]), doc["edition"]["number"]
        for row in self.store.all("SELECT edition, doc FROM book WHERE teacher=? ORDER BY edition DESC", teacher):
            if digest(json.loads(row["doc"])["scene"]["facts"]) != scene:
                break
            first = row["edition"]
        return first

    def headlines(self, teacher, count=3):
        """The best recent items for one teacher. Five days count as much as one point, and a source gets a third place only when no other has something."""
        fresh, cutoff = [], (now() - datetime.timedelta(days=AGE)).date().isoformat()
        for row in self.store.all("SELECT * FROM news WHERE state IN('new','used') AND published>=? ORDER BY published DESC", cutoff):
            score = dict(json.loads(row["teachers"])).get(teacher)
            if score:
                fresh.append((score + datetime.date.fromisoformat(row["published"]).toordinal() / 5, row))
        fresh.sort(key=lambda item: item[0], reverse=True)
        names, best, more, titles = {feed["id"]: feed["name"] for feed in self.company.feeds}, [], [], set()
        for _, row in fresh:
            item = {"date": row["published"], "source": names.get(row["source"], ""), "title": row["title"], "url": row["url"]}
            if item["title"] not in titles and not self.company.headline(item):
                titles.add(item["title"])
                (best if [other["source"] for other in best].count(item["source"]) < 2 else more).append(item)
        return sorted((best + more)[:count], key=lambda item: item["date"], reverse=True)

    # ---- step 3: draft

    def reflect(self, teacher):
        """Decide what this teacher should change today. Returns the ids of new proposals."""
        doc, made = self.company.teachers[teacher], []
        if self.store.one("SELECT 1 FROM proposals WHERE teacher=? AND state='waiting' AND author='the teacher'", teacher):
            return made
        news, missed, now_there = self.headlines(teacher), self.misses(teacher), doc.get("news", [])
        change, why, sources = {}, [], []
        if {n["url"] for n in news} - {n["url"] for n in now_there} or any(map(self.company.headline, now_there)):  # Something is new, or a place has left our list.
            change["news"] = news
            sources = [n["url"] for n in news]  # Our signature covers this note, so it holds our own words and not the ones of the article.
            why.append(f"New headlines from {', '.join(dict.fromkeys(n['source'] for n in news))}." if news else "The old headlines are gone, because we do not read their source any more.")
        old = doc.get("missed")
        if missed and (not old or old["record"] != missed["record"] or abs(old["share"] - missed["share"]) >= 10):
            change["missed"] = missed
            fact = next((f for f in doc["scene"]["facts"] if f["id"] == missed["record"]), None)
            why.append(f"{missed['share']}% of players miss {'a request where everything is in order' if fact is None else 'this record: ' + fact['where']}.")
        if change:
            made.append(self.propose(teacher, change, " ".join(why), sources, "the teacher"))
        if doc["edition"]["review_by"] <= stamp()[:10] and not self.store.one("SELECT 1 FROM proposals WHERE teacher=? AND kind='review' AND state='waiting'", teacher):
            made.append(self.propose(teacher, {"edition": {"review_by": (now() + datetime.timedelta(days=90)).date().isoformat(), "reviewed": stamp()[:10]}},
                                     "It is time for a person to read this lesson again and confirm that it still holds.", [], "the calendar"))
        return [p for p in made if p]

    def study(self, teacher):
        """Ask the author model for a deeper change, based on news and misses. Needs an API key. Always checked."""
        if not self.author:
            return None
        doc = self.company.teachers[teacher]
        rows = [row for row in self.store.all("SELECT * FROM news WHERE state IN('new','used') ORDER BY published DESC LIMIT 200")
                if teacher in dict((n, v) for n, v in json.loads(row["teachers"]))][:5]
        draft = self.author.propose(doc, [dict(row) for row in rows], self.misses(teacher))
        if not draft or not draft["change"]:
            return None
        allowed = {row["url"] for row in rows}
        return self.propose(teacher, draft["change"], draft["why"], [u for u in draft["sources"] if u in allowed], "the author model")

    def propose(self, teacher, change, why, sources, author):
        """Turn a change into a complete candidate edition, check it, and settle it."""
        base = self.company.teachers[teacher]
        doc = merge(base, change)
        return self._offer(teacher, doc, why, sources, author, [f"{path} cannot be changed" for path in differences(base, doc) if path.split(".")[0] in IDENTITY])

    def _offer(self, teacher, doc, why, sources, author, problems=()):
        """Write a complete edition down as a proposal. A teacher who is not in the book yet asks for a chair this way."""
        base = self.company.teachers.get(teacher)
        doc["edition"] = {**doc["edition"], "number": self.book.next_number(teacher), "released": stamp()[:10], "note": _plain(why, 300)}
        changed = [path for path in differences(base, doc) if path not in IGNORED] if base else sorted(doc)
        if not changed:
            return None
        problems = [*self.company.problems(doc), *problems]
        examiner = None
        if author == "the author model" and not problems:
            examiner = self.author.examine(base, doc, changed, sources)
        free = not problems and self.may_publish(teacher, changed, author, examiner)
        if free and author == "the author model":  # No person reads this one first, so the signed note does not repeat what the model says.
            doc["edition"]["note"] = "New words for the scene. The author model wrote them, and a second reading found no fault."
        kind = "new" if not base else "review" if all(path.startswith("edition.") for path in changed) else kind_of(changed)
        state = "failed" if problems else "waiting"
        key = new_id("pr")
        with self.store.tx() as db:
            db.execute("INSERT INTO proposals(id,teacher,base,kind,why,sources,author,doc,changed,checks,examiner,state,created) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (key, teacher, digest(base) if base else "", kind, _plain(why, 600), json.dumps(sources), author, json.dumps(doc, ensure_ascii=False), json.dumps(changed),
                        json.dumps(problems, ensure_ascii=False), json.dumps(examiner, ensure_ascii=False) if examiner else None, state, stamp()))
            self.store.note(None, teacher, "teacher.proposed", key, kind=kind, state=state)
        if state == "failed" and base:
            self.write(teacher, "failed", "I drafted a change and it did not pass the checks. It stays in the drawer.")
        elif free:
            self._publish(key, teacher, None)
        return key

    def may_publish(self, teacher, changed, author, examiner):
        """Only the fields that really changed count, not what the draft says about itself."""
        if author not in ("the teacher", "the author model"):
            return False
        level = self.level(teacher)
        allowed = FREE.get(level, set())
        inside = all(any(path == free or path.startswith((free + ".", free + "[")) for free in allowed) for path in changed)
        return inside and (author != "the author model" or bool(examiner and examiner.get("ok")))

    # ---- words that come from outside

    def take_files(self):
        """Offer what is new in the folder: other words for a teacher, or a teacher who is not in the book yet. An upgrade of the software arrives this way too."""
        with self.store.tx() as db:
            for name, doc in self.company.first.items():
                new, old = self.book.next_number(name) == 1, json.loads(self.store.meta(f"file:{name}") or "null") or self.book.first(name)
                if name in self.book.drafts or not new and (not old or name not in self.company.teachers) or old and digest(old) == digest(doc):
                    continue  # Not finished yet, an empty chair, or nothing new.
                problems, trail = self.company.problems(doc), json.loads(self.store.meta(f"other:{name}") or '{"words": []}')["words"]
                if new:
                    db.execute("UPDATE proposals SET state='stale', decided=? WHERE teacher=? AND state='waiting'", (stamp(), name))
                    self._offer(name, copy.deepcopy(doc), doc["edition"]["note"], [], FILE)
                elif doc["seat"] != old["seat"]:
                    problems = ["a teacher keeps its seat"]
                elif not problems and digest(words(doc)) not in trail:  # What the other academy has had already comes from there.
                    note = doc["edition"]["note"]
                    problems = self._bring(name, old, doc, note if note != old["edition"]["note"] else "The file of this teacher has new words.", FILE)[1]
                if problems:
                    self.clash[name] = problems
                else:
                    self.store.meta(f"file:{name}", json.dumps(doc, ensure_ascii=False))

    def follow(self, other=None):
        """Read over MCP what is new in the prompt book of the academy that this house follows, and offer it. `other` is a file that somebody brought along. Returns how many offers there are."""
        site, trusted = self.upstream
        if not site and not other:
            return 0
        made, trouble, other = 0, [], other or self.remote or Remote(site)
        try:
            have = [json.loads(row["item"]) for row in self.store.all("SELECT item FROM other ORDER BY seq")]
            book = other.book(len(have))
            entries, last = have + book["entries"], book["last"]
            if fingerprint(book["keys"]) != trusted:
                raise ValueError("The book is signed with other keys than the ones we trust.")
            if have and (last["seq"] < len(have) or last["seq"] == len(have) and last["hash"] != have[-1]["hash"] or book["entries"] and book["entries"][0]["entry"]["prev"] != have[-1]["hash"]):
                raise ValueError("The book does not continue the one from our last visit.")
            if problems := check_book({"keys": book["keys"], "entries": entries}, known=len(have)):
                raise ValueError(f"The book does not hold together: {problems[0]}.")
            with self.store.tx() as db:
                db.executemany("INSERT INTO other VALUES(?,?)", [(item["entry"]["seq"], json.dumps(item, ensure_ascii=False)) for item in book["entries"]])
            trail = {}
            for item in entries:
                trail.setdefault(item["entry"]["teacher"], []).append(item["entry"])
            for name in self.company.teachers.keys() & trail.keys():
                try:
                    made += self._catch_up(other, name, trail[name])
                except Exception as problem:  # One teacher does not stop the others. The next round tries again.
                    trouble.append(f"{self.company.teachers[name]['name']}: {_cause(problem)}")
        except Exception as problem:
            trouble = [f"Nothing was taken over. {_cause(problem)}"]
        with self.store.tx() as db:
            db.execute("""INSERT INTO feeds(id,checked,error,found) VALUES('other',?,?,?) ON CONFLICT(id) DO UPDATE SET checked=excluded.checked, error=excluded.error,
                found=found+excluded.found""", (stamp(), " ".join(sorted(trouble))[:600] or None, made))
        for row in self.store.all("SELECT id FROM proposals WHERE author=? AND state='waiting'", OTHER) if self.take else ():
            self.decide(row["id"], "the academy that we follow", True)
        return made

    def _catch_up(self, other, teacher, entries):
        """One teacher: find the edition over there that has our words, and offer what was changed after it."""
        seen = json.loads(self.store.meta(f"other:{teacher}") or "null")
        old, trail, made = seen["doc"] if seen else self.book.first(teacher), [entry["words"] for entry in entries], 0
        if not old:
            raise ValueError("our first edition is not the one that we signed.")
        new, mine = old, digest(words(old))
        if trail[-1] != mine:
            new = other.edition(teacher, entries[-1]["edition"])
            if digest(new) != entries[-1]["content"] or digest(words(new)) != trail[-1] or new["id"] != teacher:
                raise ValueError("the words are not the ones in the book.")
            if mine in trail:  # If we never had the same words, there is nothing to compare. Then we follow from here on.
                since = entries[len(trail) - trail[::-1].index(mine):]
                made, problems = self._bring(teacher, old, new, " ".join(entry["note"] for entry in since if entry["kind"] not in QUIET), OTHER)
                if problems:
                    raise ValueError(f"{problems[0]}. The new edition may need a newer version of the software.")
        self.store.meta(f"other:{teacher}", json.dumps({"doc": new, "words": list(dict.fromkeys(trail))}, ensure_ascii=False))
        return made

    def _bring(self, teacher, old, new, why, source):
        """Put the difference between two versions from outside on top of our own edition and offer the result. What this house changed elsewhere stays.
        Returns the number of offers and what stands in the way."""
        fixed = ("id", "seat") if source == FILE else ("id", "seat", "row", "guard")  # The guards come with the software.
        paths, over = {path for path in differences(words(old), words(new)) if path.split(".")[0] not in fixed}, []
        with self.store.tx() as db:
            for row in db.execute("SELECT id, doc, changed FROM proposals WHERE teacher=? AND author=? AND state='waiting'", (teacher, source)).fetchall():
                offered = json.loads(row["doc"])
                if any(at(offered, path) != at(new, path) for path in json.loads(row["changed"])):  # They have changed these words again.
                    paths.update(json.loads(row["changed"]))
                    over.append(row["id"])
            doc = carry(self.company.teachers[teacher], new, sorted(paths))
            problems = self.company.problems(doc)
            if problems:
                return 0, problems
            for key in over:
                db.execute("UPDATE proposals SET state='stale', decided=? WHERE id=?", (stamp(), key))
            return int(bool(self._offer(teacher, doc, why, [], source))), []

    # ---- step 4: publish, refuse, roll back

    def _rebase(self, row, live, doc):
        """The teacher has a newer edition than the one this was written for. Put the proposal on top, unless both change the same words."""
        base, mine = self.book.by_content(row["base"]), json.loads(row["changed"])
        if not base:
            return None
        theirs = [path for path in differences(base, live) if path not in IGNORED]
        if any(f"{a}.".startswith(f"{b}.") or f"{b}.".startswith(f"{a}.") for a in mine for b in theirs):
            return None
        new = carry(live, doc, mine)
        new["edition"]["note"] = doc["edition"]["note"]
        return None if self.company.problems(new) else new

    def _publish(self, key, by, reason):
        with self.store.tx() as db:
            self.book.refresh()
            row = db.execute("SELECT * FROM proposals WHERE id=? AND state='waiting'", (key,)).fetchone()
            if not row:  # Somebody else was faster.
                raise Refused("This proposal is not waiting any more.", 409)
            live, doc, new = self.company.teachers.get(row["teacher"]), json.loads(row["doc"]), row["kind"] == "new"
            if new:
                doc = None if self.book.next_number(row["teacher"]) > 1 or self.company.problems(doc) else doc
            elif not live:
                raise Refused("This chair is empty today, because its lesson is not the one that we signed. Look into that first.", 409)
            elif row["base"] != digest(live):
                doc = self._rebase(row, live, doc)
            if not doc:
                db.execute("UPDATE proposals SET state='stale', decided=? WHERE id=?", (stamp(), key))
                return None
            doc["edition"].update(number=self.book.next_number(row["teacher"]), released=stamp()[:10])
            entry = self.book.publish(doc, "first" if new else row["kind"], doc["edition"]["note"], "the teacher" if by == row["teacher"] else "a person")
            db.execute("UPDATE proposals SET state='published', decided=?, decided_by=?, reason=? WHERE id=?", (stamp(), by, reason, key))
            for item in doc.get("news", []):
                db.execute("UPDATE news SET state='used' WHERE url=? AND state='new'", (item["url"],))
            self.store.note(None, by, "teacher.published", row["teacher"], edition=entry["edition"], content=entry["content"], proposal=key)
            news = (doc.get("news") or [None])[0] if row["kind"] == "news" else None
            if news:
                self.write(row["teacher"], "news", f"New in my field: {news['title']}", news["url"])
            elif not new:  # The first edition stands in every diary anyway.
                self.write(row["teacher"], row["kind"], doc["edition"]["note"])
        return entry

    def decide(self, key, person, yes, reason=""):
        """A person says yes or no to a waiting proposal."""
        if yes:
            if not self._publish(key, person, reason):
                raise Refused("The teacher has a newer edition now, or the proposal does not fit any more. It is out of date.", 409)
            return "published"
        with self.store.tx() as db:
            row = db.execute("SELECT * FROM proposals WHERE id=? AND state='waiting'", (key,)).fetchone()
            if not row:
                raise Refused("This proposal is not waiting any more.", 409)
            db.execute("UPDATE proposals SET state='rejected', decided=?, decided_by=?, reason=? WHERE id=?", (stamp(), person, _plain(reason, 300), key))
            self.store.note(None, person, "teacher.refused", row["teacher"], proposal=key)
            if row["kind"] != "new":
                self.write(row["teacher"], "refused", "I suggested a change and a person said no." + (f" The reason: {_plain(reason, 200)}" if reason else ""))
        return "rejected"

    def roll_back(self, teacher, person, reason, edition=None):
        """Withdraw an edition with everything after it, and bring back the one before it as a new edition. Without a number, the live edition goes."""
        with self.store.tx() as db:
            self.book.refresh()
            live = db.execute("SELECT edition FROM book WHERE teacher=? AND state='live'", (teacher,)).fetchone()
            last = live["edition"] if live else 0
            first = last if edition is None else edition
            if not db.execute("SELECT 1 FROM book WHERE teacher=? AND edition=? AND state<>'withdrawn'", (teacher, first)).fetchone():
                raise Refused("Choose an edition of this teacher that is not withdrawn yet.")
            doc, said = self.book.before(teacher, first), f"Edition {last} was withdrawn." if first == last else f"Editions {first} to {last} were withdrawn."
            if not doc:
                raise Refused("There is no earlier edition.")
            doc["edition"] = {**doc["edition"], "number": self.book.next_number(teacher), "released": stamp()[:10], "note": f"{said} {_plain(reason, 200)}"}
            entry = self.book.publish(doc, "rollback", doc["edition"]["note"], "a person", withdraws=first)
            self.set_level(teacher, 0, person, "after a rollback")
            db.execute("UPDATE proposals SET state='stale', decided=? WHERE teacher=? AND state='waiting'", (stamp(), teacher))
            hit = [dict(item) for item in db.execute("""SELECT k.id, p.email, CASE c.kind WHEN 'agent' THEN c.name END AS agent FROM credentials k JOIN chairs c ON c.id=k.chair
                JOIN people p ON p.id=COALESCE(c.person, c.keeper) JOIN members m ON m.org=k.org AND m.person=p.id AND m.active=1 WHERE k.teacher=? AND k.edition BETWEEN ? AND ? AND k.revoked IS NULL AND k.until>? AND c.left IS NULL AND p.closed IS NULL
                ORDER BY k.issued""", (teacher, first, last, stamp()))]
            self.store.note(None, person, "teacher.rolled_back", teacher, withdrawn=[first, last], credentials=len(hit))
            self.write(teacher, "rollback", doc["edition"]["note"])
        return {"entry": entry, "credentials": hit}

    # ---- the diary

    def write(self, teacher, kind, text, link=None):
        with self.store.tx() as db:
            db.execute("INSERT INTO diary(teacher,at,kind,text,link) VALUES(?,?,?,?,?)", (teacher, stamp(), kind, _plain(text, 400), link))

    def diary(self, teacher=None, count=20):
        return [dict(row) for row in self.store.all("SELECT teacher, at, kind, text, link FROM diary WHERE ? IS NULL OR teacher=? ORDER BY id DESC LIMIT ?", teacher, teacher, count)]

    # ---- all of it

    def tick(self, study=0):
        """One round for the whole company. `study` limits how many teachers may call the author model."""
        self.book.refresh()
        report = {"followed": self.follow(), "feeds": self.watch(), "published": [], "waiting": [], "failed": []}
        for teacher in list(self.company.teachers):
            keys = self.reflect(teacher)
            if study and self.author and self.headlines(teacher, 1):
                key = self.study(teacher)
                study -= 1
                keys += [key] if key else []
            for key in keys:
                row = self.store.one("SELECT state FROM proposals WHERE id=?", key)
                report.setdefault(row["state"], []).append(teacher)
        return report

    def wanted(self):
        """What scanners find and no teacher covers: the seats that people are asking for."""
        rows = self.store.all("SELECT cwe, COUNT(DISTINCT org) AS orgs, SUM(hits) AS hits FROM findings WHERE teacher IS NULL AND cwe<>'' GROUP BY cwe ORDER BY orgs DESC, hits DESC LIMIT 20")
        return [dict(row) for row in rows]


def merge(base, change):
    """A copy of `base` with the change on top. Objects are merged, everything else is replaced."""
    out = copy.deepcopy(base)
    for key, value in change.items():
        out[key] = merge(out[key], value) if isinstance(value, dict) and isinstance(out.get(key), dict) and key not in ("slots", "missed") else copy.deepcopy(value)
    return out


def differences(old, new, path=""):
    """The paths that differ, with lists counted as one value."""
    if isinstance(old, dict) and isinstance(new, dict):
        out = []
        for key in sorted(set(old) | set(new)):
            out += differences(old.get(key), new.get(key), f"{path}.{key}" if path else key)
        return out
    return [] if old == new else [path]


def at(doc, path):
    """The value at a path such as scene.lure, or None."""
    for step in path.split("."):
        doc = doc.get(step) if isinstance(doc, dict) else None
    return doc


def carry(doc, new, paths):
    """A copy of `doc` with the values of `new` at these paths."""
    out = copy.deepcopy(doc)
    for path in paths:
        *way, last = path.split(".")
        place, source = out, at(new, ".".join(way)) if way else new
        for step in way:
            place = place.setdefault(step, {})
        if isinstance(source, dict) and last in source:
            place[last] = copy.deepcopy(source[last])
        else:
            place.pop(last, None)
    return out


def kind_of(changed):
    roots = {path.split(".")[0] for path in changed}
    if roots <= {"news"}:
        return "news"
    if roots <= {"news", "missed"}:
        return "missed" if "news" not in roots else "news"
    if all(path.startswith(("scene.slots", "scene.lure", "scene.scare", "news", "missed")) for path in changed):
        return "scene"
    return "lesson"
