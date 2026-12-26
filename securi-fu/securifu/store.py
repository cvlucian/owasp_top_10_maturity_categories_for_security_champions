"""SQLite storage. One file, write-ahead log, and a ledger that cannot be edited quietly."""

import contextlib
import datetime
import json
import os
import pathlib
import secrets
import sqlite3
import threading

from .canon import digest

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS orgs(
  id TEXT PRIMARY KEY, name TEXT NOT NULL, plan TEXT NOT NULL, chairs INTEGER NOT NULL, staff INTEGER NOT NULL DEFAULT 0, state TEXT NOT NULL DEFAULT 'open',
  created TEXT NOT NULL, settings TEXT NOT NULL DEFAULT '{}', customer TEXT, subscription TEXT UNIQUE, paid_until TEXT);
CREATE TABLE IF NOT EXISTS people(
  id TEXT PRIMARY KEY, email TEXT UNIQUE, name TEXT NOT NULL DEFAULT '', created TEXT NOT NULL, closed TEXT, tell TEXT);  -- tell: since when somebody waits for the mail that the plans are open
CREATE TABLE IF NOT EXISTS members(
  org TEXT NOT NULL REFERENCES orgs(id), person TEXT NOT NULL REFERENCES people(id), role TEXT NOT NULL CHECK(role IN('owner','manager','member')),
  created TEXT NOT NULL, external TEXT, active INTEGER NOT NULL DEFAULT 1, name TEXT NOT NULL DEFAULT '', email TEXT, PRIMARY KEY(org, person)) WITHOUT ROWID;
CREATE VIEW IF NOT EXISTS faces AS SELECT m.org, m.person, m.role, m.created, m.external, m.active, COALESCE(NULLIF(m.name,''), p.name) AS name, COALESCE(m.email, p.email) AS email
  FROM members m JOIN people p ON p.id=m.person;
CREATE TABLE IF NOT EXISTS chairs(
  id TEXT PRIMARY KEY, org TEXT NOT NULL REFERENCES orgs(id), kind TEXT NOT NULL CHECK(kind IN('person','agent')),
  person TEXT REFERENCES people(id), keeper TEXT REFERENCES people(id), name TEXT NOT NULL DEFAULT '', about TEXT NOT NULL DEFAULT '',
  build TEXT, build_digest TEXT, created TEXT NOT NULL, left TEXT, staff INTEGER NOT NULL DEFAULT 0, UNIQUE(org, person));  -- staff: a chair for the teachers for everyone only
CREATE TABLE IF NOT EXISTS assignments(
  id TEXT PRIMARY KEY, org TEXT NOT NULL REFERENCES orgs(id), chair TEXT NOT NULL REFERENCES chairs(id), teacher TEXT NOT NULL,
  reason TEXT NOT NULL DEFAULT '', opens TEXT NOT NULL, due TEXT NOT NULL, repeat_days INTEGER NOT NULL DEFAULT 0, by TEXT, created TEXT NOT NULL, done TEXT, play TEXT,
  needs TEXT NOT NULL DEFAULT 'exam' CHECK(needs IN('exam','training')));
CREATE INDEX IF NOT EXISTS assignments_open ON assignments(org, done, due);
CREATE TABLE IF NOT EXISTS plays(
  id TEXT PRIMARY KEY, chair TEXT REFERENCES chairs(id), org TEXT REFERENCES orgs(id), teacher TEXT NOT NULL, edition INTEGER NOT NULL,
  content TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN('practice','exam','bell')), agent INTEGER NOT NULL, build TEXT, state TEXT NOT NULL,
  created TEXT NOT NULL, expires TEXT NOT NULL, finished TEXT, passed INTEGER, right_ INTEGER);
CREATE INDEX IF NOT EXISTS plays_chair ON plays(chair, teacher, kind, finished);
CREATE TABLE IF NOT EXISTS trainings(
  id TEXT PRIMARY KEY, chair TEXT REFERENCES chairs(id), org TEXT REFERENCES orgs(id), teacher TEXT NOT NULL, edition INTEGER NOT NULL, agent INTEGER NOT NULL,
  way TEXT NOT NULL CHECK(way IN('talk','path')), state TEXT NOT NULL, created TEXT NOT NULL, touched TEXT NOT NULL, done TEXT);
CREATE INDEX IF NOT EXISTS trainings_chair ON trainings(chair, teacher, done);
CREATE TABLE IF NOT EXISTS misses(
  teacher TEXT NOT NULL, edition INTEGER NOT NULL, record TEXT NOT NULL, truth TEXT NOT NULL, month TEXT NOT NULL,
  seen INTEGER NOT NULL DEFAULT 0, missed INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(teacher, edition, record, truth, month)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS credentials(
  id TEXT PRIMARY KEY, chair TEXT NOT NULL REFERENCES chairs(id), org TEXT NOT NULL REFERENCES orgs(id), teacher TEXT NOT NULL, edition INTEGER NOT NULL,
  play TEXT NOT NULL UNIQUE REFERENCES plays(id), build TEXT, issued TEXT NOT NULL, until TEXT NOT NULL, slot INTEGER NOT NULL UNIQUE,
  revoked TEXT, reason TEXT, doc TEXT NOT NULL, shown TEXT);  -- shown: the name that the holder wants on the public page
CREATE INDEX IF NOT EXISTS credentials_chair ON credentials(chair, teacher, issued);
CREATE TABLE IF NOT EXISTS lost(slot INTEGER PRIMARY KEY);
CREATE TABLE IF NOT EXISTS calls(
  id TEXT PRIMARY KEY, play TEXT NOT NULL REFERENCES plays(id), person TEXT NOT NULL REFERENCES people(id), guesses TEXT NOT NULL,
  trusted INTEGER NOT NULL, doubted INTEGER NOT NULL, matched INTEGER NOT NULL, created TEXT NOT NULL, UNIQUE(play, person));
CREATE TABLE IF NOT EXISTS ledger(
  seq INTEGER PRIMARY KEY, at TEXT NOT NULL, org TEXT, actor TEXT NOT NULL, action TEXT NOT NULL, subject TEXT NOT NULL,
  data TEXT NOT NULL, prev TEXT NOT NULL, hash TEXT NOT NULL UNIQUE);
CREATE INDEX IF NOT EXISTS ledger_org ON ledger(org, seq);
CREATE TRIGGER IF NOT EXISTS ledger_no_edit BEFORE UPDATE ON ledger BEGIN SELECT RAISE(ABORT, 'The ledger is append only.'); END;
CREATE TRIGGER IF NOT EXISTS ledger_no_delete BEFORE DELETE ON ledger BEGIN SELECT RAISE(ABORT, 'The ledger is append only.'); END;
CREATE TABLE IF NOT EXISTS book(
  seq INTEGER PRIMARY KEY, teacher TEXT NOT NULL, edition INTEGER NOT NULL, content TEXT NOT NULL, entry TEXT NOT NULL, signatures TEXT NOT NULL,
  hash TEXT NOT NULL UNIQUE, doc TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'live' CHECK(state IN('live','past','withdrawn')), UNIQUE(teacher, edition));
CREATE TRIGGER IF NOT EXISTS book_no_edit BEFORE UPDATE OF seq, teacher, edition, content, entry, hash, doc ON book
  BEGIN SELECT RAISE(ABORT, 'The prompt book is append only.'); END;
CREATE TRIGGER IF NOT EXISTS book_no_delete BEFORE DELETE ON book BEGIN SELECT RAISE(ABORT, 'The prompt book is append only.'); END;
CREATE TABLE IF NOT EXISTS other(seq INTEGER PRIMARY KEY, item TEXT NOT NULL);  -- the prompt book of the academy that this house follows, checked
CREATE TABLE IF NOT EXISTS news(
  id TEXT PRIMARY KEY, source TEXT NOT NULL, url TEXT NOT NULL, title TEXT NOT NULL, summary TEXT NOT NULL, published TEXT, seen TEXT NOT NULL,
  cwe TEXT NOT NULL DEFAULT '[]', teachers TEXT NOT NULL DEFAULT '[]', state TEXT NOT NULL DEFAULT 'new', note TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS feeds(
  id TEXT PRIMARY KEY, checked TEXT, etag TEXT, modified TEXT, content TEXT, error TEXT, found INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS proposals(
  id TEXT PRIMARY KEY, teacher TEXT NOT NULL, base TEXT NOT NULL, kind TEXT NOT NULL, why TEXT NOT NULL, sources TEXT NOT NULL, author TEXT NOT NULL,
  doc TEXT NOT NULL, changed TEXT NOT NULL, checks TEXT NOT NULL, examiner TEXT, state TEXT NOT NULL CHECK(state IN('waiting','published','rejected','failed','stale')),
  created TEXT NOT NULL, decided TEXT, decided_by TEXT, reason TEXT);
CREATE TABLE IF NOT EXISTS trust(teacher TEXT PRIMARY KEY, level INTEGER NOT NULL DEFAULT 1, since TEXT NOT NULL, note TEXT NOT NULL DEFAULT '') WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS diary(
  id INTEGER PRIMARY KEY, teacher TEXT NOT NULL, at TEXT NOT NULL, kind TEXT NOT NULL, text TEXT NOT NULL, link TEXT);
CREATE INDEX IF NOT EXISTS diary_teacher ON diary(teacher, id);
CREATE TABLE IF NOT EXISTS logins(token TEXT PRIMARY KEY, email TEXT NOT NULL, created TEXT NOT NULL, expires TEXT NOT NULL, used TEXT, person TEXT, door TEXT, tell INTEGER NOT NULL DEFAULT 0) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS identities(service TEXT NOT NULL, number TEXT NOT NULL, person TEXT NOT NULL REFERENCES people(id), created TEXT NOT NULL, used TEXT NOT NULL, PRIMARY KEY(service, number)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, person TEXT NOT NULL REFERENCES people(id), created TEXT NOT NULL, expires TEXT NOT NULL,
  fresh TEXT NOT NULL, method TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS passkeys(id TEXT PRIMARY KEY, person TEXT NOT NULL REFERENCES people(id), public TEXT NOT NULL, count INTEGER NOT NULL,
  name TEXT NOT NULL, created TEXT NOT NULL, used TEXT) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS challenges(token TEXT PRIMARY KEY, kind TEXT NOT NULL, data TEXT NOT NULL, expires TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS apikeys(token TEXT PRIMARY KEY, id TEXT NOT NULL UNIQUE, org TEXT NOT NULL REFERENCES orgs(id), chair TEXT REFERENCES chairs(id),
  scope TEXT NOT NULL CHECK(scope IN('agent','org','scim')), name TEXT NOT NULL, by TEXT, created TEXT NOT NULL, expires TEXT NOT NULL, revoked TEXT, used TEXT) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS findings(
  id TEXT PRIMARY KEY, org TEXT NOT NULL REFERENCES orgs(id), tool TEXT NOT NULL, rule TEXT NOT NULL, cwe TEXT NOT NULL, title TEXT NOT NULL, teacher TEXT,
  hits INTEGER NOT NULL, first TEXT NOT NULL, last TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'open', UNIQUE(org, tool, rule));
CREATE TABLE IF NOT EXISTS outbox(id TEXT PRIMARY KEY, to_ TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL, created TEXT NOT NULL,
  until TEXT, tries INTEGER NOT NULL DEFAULT 0, next TEXT NOT NULL DEFAULT '', sent TEXT, error TEXT);
CREATE TABLE IF NOT EXISTS hits(bucket TEXT PRIMARY KEY, count INTEGER NOT NULL, until REAL NOT NULL) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, seen TEXT NOT NULL) WITHOUT ROWID;
"""
NUMBER = "7"  # Counts up when the tables change, or the form of what is in them.
ZERO = "sha256:" + "0" * 64


_ahead = datetime.timedelta()


def now():
    return datetime.datetime.now(datetime.timezone.utc) + _ahead


@contextlib.contextmanager
def moved(**delta):
    """Let the clock show another time. For the demo team and for tests."""
    global _ahead
    before, _ahead = _ahead, datetime.timedelta(**delta)
    try:
        yield
    finally:
        _ahead = before


def stamp(moment=None):
    return (moment or now()).astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def later(**delta):
    return stamp(now() + datetime.timedelta(**delta))


def parse(text):
    return datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)


def new_id(prefix):
    return f"{prefix}_{secrets.token_hex(10)}"


class Store:
    def __init__(self, path):
        self.path, self._local = str(path), threading.local()
        pathlib.Path(path).parent.mkdir(0o700, parents=True, exist_ok=True)
        os.close(os.open(path, os.O_WRONLY | os.O_CREAT, 0o600))  # Nobody else on this machine reads it.
        try:
            if self.one("SELECT 1 FROM sqlite_master WHERE name='meta'") and self.meta("schema") != NUMBER:
                raise SystemExit(f"The database {self.path} was made by another version of Securi Fu. Use that version, or start with a new folder.")
        except sqlite3.OperationalError:
            raise
        except sqlite3.DatabaseError as problem:
            raise SystemExit(f"The database {self.path} cannot be read: {problem}. Move it away and put a copy back with: securifu restore FILE") from None
        self.db.executescript(SCHEMA)
        self.db.execute("INSERT OR IGNORE INTO meta VALUES('schema',?)", (NUMBER,))

    def _open(self):
        db = sqlite3.connect(self.path, timeout=15, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA trusted_schema=OFF")
        return db

    @property
    def db(self):
        if getattr(self._local, "db", None) is None:
            self._local.db = self._open()
        return self._local.db

    def close(self):
        """Close the connection of this thread."""
        if getattr(self._local, "db", None) is not None:
            self._local.db.close()
            self._local.db = None

    @contextlib.contextmanager
    def tx(self):
        """A write transaction. Nested use joins the outer one."""
        db = self.db
        if db.in_transaction:
            yield db
            return
        db.execute("BEGIN IMMEDIATE")
        try:
            yield db
        except BaseException:
            db.execute("ROLLBACK")
            raise
        db.execute("COMMIT")

    @contextlib.contextmanager
    def still(self):
        """Everything that is read inside comes from one moment, while others go on writing."""
        db = self.db
        if db.in_transaction:
            yield db
            return
        db.execute("BEGIN")
        try:
            yield db
        finally:
            db.execute("ROLLBACK")

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def meta(self, key, value=None):
        if value is None:
            row = self.one("SELECT value FROM meta WHERE key=?", key)
            return row["value"] if row else None
        with self.tx() as db:
            db.execute("INSERT INTO meta VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
        return value

    # ---- the ledger

    def note(self, org, actor, action, subject, **data):
        """Append one line to the ledger. It holds identifiers and digests, never names or addresses."""
        with self.tx() as db:
            last = db.execute("SELECT seq, hash FROM ledger ORDER BY seq DESC LIMIT 1").fetchone()
            line = {"seq": (last["seq"] + 1) if last else 1, "at": stamp(), "org": org, "actor": actor, "action": action,
                    "subject": subject, "data": data, "prev": last["hash"] if last else ZERO}
            line["hash"] = digest(line)
            db.execute("INSERT INTO ledger VALUES(:seq,:at,:org,:actor,:action,:subject,:data,:prev,:hash)",
                       {**line, "data": json.dumps(data, ensure_ascii=False, sort_keys=True)})
            return line

    def ledger(self, org=None):
        rows = self.all("SELECT * FROM ledger WHERE org IS ? OR ? IS NULL ORDER BY seq", org, org)
        return [{**dict(row), "data": json.loads(row["data"])} for row in rows]

    def check_ledger(self, after=0):
        """Recompute the chain, from its beginning or after a line that is known. Returns the number of the first broken line, or None."""
        prev, expected = self.one("SELECT hash FROM ledger WHERE seq=?", after)["hash"] if after else ZERO, after + 1
        for row in self.db.execute("SELECT * FROM ledger WHERE seq>? ORDER BY seq", (after,)):
            try:
                line = {**dict(row), "data": json.loads(row["data"])}
                claimed = line.pop("hash")
                if line["seq"] != expected or line["prev"] != prev or digest(line) != claimed:
                    return expected
            except ValueError:  # What cannot be read did not come from us.
                return expected
            prev, expected = claimed, expected + 1
        return None

    # ---- limits

    def allow(self, bucket, count, seconds):
        """A fixed-window limit. Returns True while there is room."""
        clock = now().timestamp()
        with self.tx() as db:
            row = db.execute("SELECT count, until FROM hits WHERE bucket=?", (bucket,)).fetchone()
            if not row or row["until"] <= clock:
                if not secrets.randbelow(500):  # Now and then, so that many strange addresses cannot fill the disk before the daily round.
                    db.execute("DELETE FROM hits WHERE until<?", (clock,))
                db.execute("INSERT INTO hits VALUES(?,1,?) ON CONFLICT(bucket) DO UPDATE SET count=1, until=excluded.until", (bucket, clock + seconds))
                return True
            if row["count"] >= count:
                return False
            db.execute("UPDATE hits SET count=count+1 WHERE bucket=?", (bucket,))
            return True

    def sweep(self):
        """Remove what is no longer needed: used links, old sessions, unfinished plays and most of old practice. Exams that are over stay."""
        clock, ago = stamp(), lambda days: stamp(now() - datetime.timedelta(days=days))
        with self.tx() as db:
            db.execute("DELETE FROM hits WHERE until<?", (now().timestamp(),))
            db.execute("DELETE FROM logins WHERE expires<?", (clock,))
            db.execute("DELETE FROM sessions WHERE expires<?", (clock,))
            db.execute("DELETE FROM challenges WHERE expires<?", (clock,))
            db.execute("DELETE FROM plays WHERE created<? AND (chair IS NULL OR finished IS NULL AND kind<>'exam')", (ago(2),))
            db.execute("DELETE FROM plays WHERE created<? AND finished IS NULL", (ago(14),))
            db.execute("UPDATE plays SET state='{}' WHERE created<? AND kind<>'exam' AND state<>'{}'", (ago(2),))  # Of practice, only the teacher, the day and the result stay.
            db.execute("""DELETE FROM plays WHERE created<? AND kind<>'exam' AND id NOT IN (SELECT id FROM (SELECT id, ROW_NUMBER() OVER (PARTITION BY chair, teacher, passed ORDER BY finished DESC) AS place
                FROM plays WHERE kind<>'exam') WHERE place=1)""", (ago(90),))
            db.execute("DELETE FROM trainings WHERE done IS NULL AND touched<? OR chair IS NULL AND touched<?", (ago(90), ago(2)))
            db.execute("DELETE FROM outbox WHERE sent<? OR created<?", (ago(2), ago(14)))
            db.execute("UPDATE findings SET state='gone' WHERE state='open' AND last<?", (ago(90),))  # Nobody has reported them for a season.
            db.execute("DELETE FROM findings WHERE last<?", (ago(365),))
            db.execute("DELETE FROM news WHERE published<?", (ago(120)[:10],))
            db.execute("DELETE FROM events WHERE seen<?", (ago(60),))
            db.execute("UPDATE proposals SET doc='{}' WHERE state<>'waiting' AND COALESCE(decided, created)<?", (ago(180),))  # Who decided what and why stays. The words are in the book.

    def backup(self, target):
        """A consistent copy while the server runs. It has a connection of its own, because SQLite copies nothing over one that is writing."""
        os.close(os.open(target, os.O_WRONLY | os.O_CREAT, 0o600))
        with contextlib.closing(self._open()) as own, contextlib.closing(sqlite3.connect(target)) as copy:
            own.backup(copy)

    def restore(self, source):
        """Put a copy in the place of the database, while the server runs. A damaged copy, or a file of another kind, changes nothing."""
        try:
            with contextlib.closing(sqlite3.connect(pathlib.Path(source).resolve(strict=True).as_uri() + "?mode=ro&immutable=1", uri=True)) as copy:
                made = copy.execute("SELECT value FROM meta WHERE key='schema'").fetchone()
                if copy.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or not made:
                    raise sqlite3.DatabaseError("the copy is damaged")
                if made[0] != NUMBER:
                    raise sqlite3.DatabaseError("the copy was made by another version")
                copy.backup(self.db)
        except (OSError, sqlite3.Error) as problem:
            raise ValueError(f"{source} cannot be used: {problem}") from None
