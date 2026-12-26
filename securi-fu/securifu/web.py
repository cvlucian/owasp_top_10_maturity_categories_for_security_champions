"""The website and its API: one WSGI application, no framework.

Every answer goes through `Site.__call__`, so the checks on host, origin, size and session, and the
headers that protect a page, are in one place.
"""

import contextlib
import dataclasses
import datetime
import hashlib
import ipaddress
import json
import re
import socketserver
import threading
import traceback
from http.cookies import CookieError, SimpleCookie
from urllib.parse import parse_qsl, urlsplit
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer, make_server

from . import __version__, bell, compliance, credentials, findings, launch, mail, offline, pages, skills
from .a2a import Desk
from .auth import Auth
from .billing import Billing, compare
from .canon import loads
from .files import SECURITY, SHARED, everything
from .guards import tongues
from .house import Refused, clean
from .mcp import Server
from .scim import Scim, dump
from .doors import Doors
from .sso import Sso
from .store import now, stamp
from .tools import Caller, Tools

ROUTES = []
POLICY = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; manifest-src 'self'; "
          "form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
SMALL, USUAL, SCAN = 64_000, 300_000, 6_000_000  # Bytes. The proxy in front takes in the small ones completely.


def route(method, pattern, limit=USUAL, browser=False):
    """Register a handler. `browser` marks an action that needs a session, so it has to come from our own pages."""
    def keep(work):
        ROUTES.append((method, re.compile(pattern.replace("<id>", r"([A-Za-z0-9_-]{1,80})").replace("<day>", r"(\d{4}-\d{2}-\d{2})") + r"\Z"), work, limit, browser))
        return work
    return keep


@dataclasses.dataclass
class Ask:
    """One request."""
    method: str
    path: str
    query: dict
    headers: dict
    body: bytes
    peer: str
    cookies: dict
    session: object = None

    def json(self):
        if self.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
            raise Refused("Send application/json.", 415)
        try:
            doc = loads(self.body, SCAN)
        except ValueError:
            raise Refused("This is not valid JSON.") from None
        if not isinstance(doc, dict):
            raise Refused("Send a JSON object.")
        return doc

    def person(self):
        if not self.session:
            raise Refused("Please sign in.", 401)
        return self.session["person"]

    def fresh(self, org=None):
        """For steps that would hurt most in the wrong hands: a sign-in of the last half hour. A step inside `org` may also rest on the sign-in service of that organisation."""
        self.person()
        if self.session.org and self.session.org != org:
            raise Refused("Sign in again with a link or a passkey, then repeat this step. The sign-in service of an organisation does not open it.", 403)
        if not self.session.fresh:
            raise Refused("Sign in again, then repeat this step. It protects your account.", 403)
        return self.session["person"]


@dataclasses.dataclass
class Reply:
    body: object = b""
    kind: str = "application/json"
    status: int = 200
    keep: int = 0  # seconds that others may keep it
    headers: dict = dataclasses.field(default_factory=dict)
    shared: bool = False  # other websites may read it


def go(url, **headers):
    return Reply(b"", "text/plain", 303, headers={"Location": url, **headers})


def text(body, kind, keep=300, **more):
    return Reply(body, f"{kind}; charset=utf-8", keep=keep, **more)


class Site:
    def __init__(self, academy):
        self.academy, self.config, self.house, self.store, self.company = academy, academy.config, academy.house, academy.store, academy.company
        self.auth, self.billing, self.scim, self.tools = Auth(academy), Billing(academy), Scim(academy), Tools(academy)
        self.sso, self.mcp, self.desk = Sso(academy, self.auth), Server(academy), Desk(academy)
        self.doors = self.auth.doors = Doors(academy, self.auth)
        self.files = everything()
        self.pages = pages.Pages(academy, {name: item[2] for name, item in self.files.items()})
        self.cookie, self.way = ("__Host-chair", "__Host-with") if self.config.live else ("chair", "with")
        self._made, self._lock, self._prices, self._large = {}, threading.Lock(), None, threading.Semaphore(4)

    def prices(self, config, plans):
        """The comparison with Stripe, asked again after ten minutes at most."""
        if not self._prices or now() - self._prices[0] > datetime.timedelta(minutes=10):
            self._prices = now(), compare(config, plans)
        return self._prices[1]

    def made(self, name, build):
        """Files that depend on the faculty and on our keys only: made once for each state of both."""
        state = self.academy.book.seated, self.academy.keys.number
        with self._lock:
            if self._made.get("state") != state:
                self._made = {"state": state}
            if name not in self._made:
                self._made[name] = build()
            return self._made[name]

    # ---- WSGI

    def __call__(self, environ, start):
        headers = {key[5:].replace("_", "-").lower(): value for key, value in environ.items() if key.startswith("HTTP_")}
        headers.update({name.lower().replace("_", "-"): environ[name] for name in ("CONTENT_TYPE", "CONTENT_LENGTH") if environ.get(name)})
        method = environ["REQUEST_METHOD"]
        path = environ.get("PATH_INFO", "/").encode("latin-1", "replace").decode("utf-8", "replace") or "/"
        try:
            reply = self._answer(method, path, headers, environ)
        except Refused as problem:
            reply = self._refuse(path, problem.status, str(problem))
        except Exception:  # noqa: BLE001  The visitor gets no details. The log does.
            traceback.print_exc(file=environ.get("wsgi.errors"))
            reply = self._refuse(path, 500, "Something broke on our side. It is in our log.")
        return self._send(reply, method, headers, start)

    def _answer(self, method, path, headers, environ):
        self.academy.book.refresh()  # The daily round or another worker may have published since the last request.
        if path == "/healthz":
            return Reply({"ok": True})
        host = headers.get("host", "").lower()
        if host != self.config.host and not (not self.config.live and re.fullmatch(r"(localhost|127\.0\.0\.1)(:\d+)?", host)):
            raise Refused("There is no such house at this address.", 421)
        if method not in ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"):
            raise Refused("This method is not used here.", 405)
        origin, own = headers.get("origin"), {self.config.site} | (set() if self.config.live else {f"http://{host}"})
        if method not in ("GET", "HEAD") and origin is not None and origin not in own:
            raise Refused("This request came from another website.", 403)
        if len(path) > 600 or "\0" in path:
            raise Refused("There is nothing here.", 404)
        asked = "GET" if method == "HEAD" else method
        known = False
        for want, pattern, work, limit, browser in ROUTES:
            found = pattern.match(path)
            if not found:
                continue
            known = True
            if want != asked:
                continue
            ask = Ask(asked, path, dict(parse_qsl(environ.get("QUERY_STRING", "")[:4000], keep_blank_values=True)), headers, b"", self._peer(environ, headers), self._cookies(headers))
            if browser or asked == "GET":
                ask.session = self.auth.session(ask.cookies.get(self.cookie))
            if browser and asked != "GET" and origin is None:
                raise Refused("This request has no origin.", 403)
            ask.body = self._body(environ, limit, ask)
            out = work(self, ask, *found.groups())
            return out if isinstance(out, Reply) else Reply(out)
        if asked == "GET" and path in self.files:
            raw, kind, _ = self.files[path]
            return Reply(raw, kind, keep=31_536_000 if "v=" in environ.get("QUERY_STRING", "") else 3600, shared=path.startswith(SHARED))
        raise Refused("This method is not used here.", 405) if known else Refused("There is nothing here.", 404)

    def _body(self, environ, limit, ask):
        """What the caller sent. A large request keeps a thread busy until its last byte, so it needs a caller that we know, and only a few come in at the same time."""
        try:
            size = int(environ.get("CONTENT_LENGTH") or 0)
        except ValueError:
            raise Refused("The length is not a number.") from None
        if size > limit:
            raise Refused("This is too large.", 413)
        if size <= SMALL:
            return environ["wsgi.input"].read(size) if size > 0 else b""
        if not ask.session and not self.caller(ask).org:
            raise Refused("A large file needs the key of your organisation or of a registered agent.", 401)
        if not self._large.acquire(blocking=False):  # Waiting here would keep the thread busy as well.
            raise Refused("Others are sending large files right now. Please try again in a minute.", 503)
        try:
            return environ["wsgi.input"].read(size)
        finally:
            self._large.release()

    def _peer(self, environ, headers):
        """A pseudonym for the address of the caller. We count with it and never store the address."""
        peer = environ.get("REMOTE_ADDR", "")
        if self.config.proxies:
            chain = [part.strip() for part in headers.get("x-forwarded-for", "").split(",") if part.strip()]
            peer = chain[-self.config.proxies] if len(chain) >= self.config.proxies else peer
        with contextlib.suppress(ValueError):  # One household or office usually has a whole /64.
            address = ipaddress.ip_address(peer)
            address = getattr(address, "ipv4_mapped", None) or address
            peer = str(ipaddress.ip_network((address, 64), strict=False) if address.version == 6 else address)
        return hashlib.sha256(f"{self.academy.keys.pepper}{stamp()[:10]}{peer}".encode()).hexdigest()[:20]

    def _cookies(self, headers):
        try:
            return {key: item.value for key, item in SimpleCookie(headers.get("cookie", "")[:4000]).items()}
        except CookieError:
            return {}

    def _refuse(self, path, status, words):
        if path.startswith(("/api/", "/mcp", "/a2a")):
            return Reply({"error": words}, status=status)
        if path.startswith("/scim/"):
            return Reply(dump({"schemas": ["urn:ietf:params:scim:api:messages:2.0:Error"], "status": str(status), "detail": words}), "application/scim+json", status)
        return Reply(self.pages.problem(status, words), "text/html; charset=utf-8", status)

    def _send(self, reply, method, headers, start):
        body = reply.body
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode()
        elif isinstance(body, str):
            body = body.encode()
        out = {"Content-Type": reply.kind, **SECURITY}
        if reply.kind.startswith("text/html"):
            out["Content-Security-Policy"] = POLICY + ("; upgrade-insecure-requests" if self.config.live else "")
        elif reply.kind.startswith("image/svg"):
            out["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'"
        if reply.shared:
            out["Access-Control-Allow-Origin"] = "*"
        out["Cross-Origin-Resource-Policy"] = "cross-origin" if reply.shared else "same-origin"
        if self.config.live:
            out["Strict-Transport-Security"] = "max-age=31536000"
        status = reply.status
        if reply.keep and status == 200:
            tag = f'"{hashlib.sha256(body).hexdigest()[:20]}"'
            out["Cache-Control"], out["ETag"] = f"public, max-age={reply.keep}" + (", immutable" if reply.keep > 86400 else ""), tag
            if tag in headers.get("if-none-match", ""):
                status, body = 304, b""
        else:
            out["Cache-Control"] = "no-store"
        out.update(reply.headers)
        if status != 304:
            out["Content-Length"] = str(len(body))
        words = {200: "OK", 201: "Created", 202: "Accepted", 204: "No Content", 303: "See Other", 304: "Not Modified"}.get(status, "Problem")
        start(f"{status} {words}", [(key, str(value)) for key, value in out.items()])
        return [b"" if method == "HEAD" else body]

    # ---- who asks

    def caller(self, ask):
        """The agent or organisation behind a key. A key that does not count is refused, so nobody works without knowing it."""
        kind, _, token = ask.headers.get("authorization", "").partition(" ")
        token = token.strip()
        if not token:
            return Caller(ask.peer)
        row = self.house.key(token) if kind.lower() == "bearer" else None
        if not row or row["scope"] == "scim":
            raise Refused("This key does not count. It may be old or withdrawn.", 401)
        if not self.store.allow(f"key:{row['id']}", 1200, 600):
            raise Refused("Too many requests with this key. Wait a few minutes.", 429)
        return Caller(ask.peer, row["chair"], row["org"], row["scope"])

    def open_org(self, ask, org, *roles):
        """The organisation of a signed-in person, if their role allows the step."""
        person = ask.person()
        if ask.session.org and ask.session.org != org:
            raise Refused("There is no such organisation.", 404)
        role = self.house.need(org, person, *roles)
        if self.sso.closed(org, ask.session, role):
            raise Refused("This organisation opens only with its own sign-in service.", 403)
        return person

    def backstage(self, ask):
        person = ask.person()
        inside = ask.session["email"] in self.config.owners or (not self.config.live and not self.config.owners)
        if not inside or ask.session.org:
            raise Refused("There is nothing here.", 404)
        return person

    def session_cookie(self, token, days=30):
        return f"{self.cookie}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={days * 86400 if token else 0}" + ("; Secure" if self.config.live else "")

    def way_cookie(self, state):
        """Ties the way to Google or LinkedIn and back, and the mail that may follow, to one browser."""
        return f"{self.way}={state}; Path=/; HttpOnly; SameSite=Lax; Max-Age=1800" + ("; Secure" if self.config.live else "")

    def post(self):
        """Send waiting mail without keeping the visitor waiting."""
        def work():
            try:
                mail.send(self.store, self.config)
            finally:
                self.store.close()
        if self.config.mails:
            threading.Thread(target=work, daemon=True).start()


# ---- pages

def page(name, keep=300):
    def show(site, ask):
        return Reply(getattr(site.pages, name)(), "text/html; charset=utf-8", keep=keep)
    return show


for _path, _name in {"/": "home", "/compare": "compare", "/your-place": "place", "/exam": "exam", "/guards": "guards", "/agents": "agents", "/offline": "offline", "/compliance": "compliance", "/plans": "plans", "/about": "about", "/promptbook": "promptbook",
                     "/trust": "trust", "/privacy": "privacy", "/terms": "terms", "/empty-chair": "empty_chair", "/bell": "bell", "/training": "training"}.items():
    route("GET", re.escape(_path))(page(_name))
for _path, _name in {"/enter": "enter", "/verify": "verify"}.items():
    route("GET", _path)(page(_name, 0))


@route("GET", "/app")
def app_page(site, ask):
    return Reply(site.pages.app(bool(ask.session)), "text/html; charset=utf-8")


@route("GET", "/training/<id>")
def kind_page(site, ask, name):
    kind = site.company.kinds.get(name)
    if not kind or not site.company.trains(name)[0]:
        raise Refused("There is no such type of training here. Choose one of the others.", 404)
    return text(site.pages.kind(kind), "text/html")


@route("GET", "/languages")
def languages_page(site, ask):
    if "nathan" not in site.company.teachers:
        raise Refused("Nathan has no seat here yet, and only he proposes languages.", 404)
    asked = {key: ask.query[key][:20] for key in ("now", "part", "gain", "pause", "new", "by") if key in ask.query}
    if wrong := tongues.known(**asked):
        raise Refused(f"Nathan does not know this answer to the question “{wrong}”. Choose one from his list.", 400)
    return text(site.pages.languages(asked), "text/html")


@route("GET", "/find")
def found_part(site, ask):
    """What the search finds, as a small part that the script puts below the field."""
    return text(site.pages.found(ask.query.get("q", "")[:300]), "text/html")


@route("GET", "/faculty")
def faculty_page(site, ask):
    return text(site.pages.faculty(ask.query.get("q", "")[:300]), "text/html")


def the_teacher(site, name):
    doc = site.company.teachers.get(name)
    if not doc and site.store.one("SELECT 1 FROM book WHERE teacher=?", name):
        raise Refused(f"{site.company.known(name)['name']} does not teach today. The lesson on file is not the one that we signed, so a person has to look at it first.", 503)
    if not doc:
        raise Refused("There is no teacher with that name.", 404)
    return doc


@route("GET", "/faculty/<id>")
def teacher_page(site, ask, name):
    return text(site.pages.teacher(the_teacher(site, name)), "text/html")


@route("GET", "/faculty/<id>/card")
def profile_card(site, ask, name):
    return text(site.pages.card(the_teacher(site, name)), "text/html")


@route("GET", "/faculty/<id>/SKILL.md")
def teacher_skill(site, ask, name):
    return text(skills.skill(site.academy, the_teacher(site, name)), "text/markdown", shared=True)


@route("GET", "/faculty/<id>/agent-card.json")
@route("GET", "/a2a/<id>/.well-known/agent-card.json")  # Here a client looks that knows only the A2A address of a teacher.
def teacher_card(site, ask, name):
    return Reply(site.made(f"card:{name}", lambda: site.desk.card(the_teacher(site, name))), keep=300, shared=True)


@route("GET", r"/faculty/<id>/editions/(\d{1,6})\.json")
def teacher_edition(site, ask, name, number):
    doc, state = site.academy.book.edition(name, int(number))
    if not state:
        raise Refused("There is no such edition.", 404)
    if not doc:
        raise Refused("The text on file is not the one that we signed, so nobody gets it.", 503)
    return Reply({"state": state, "doc": doc}, keep=300, shared=True)


@route("GET", "/bell/<day>")
def bell_page(site, ask, day):
    try:
        found = datetime.date.fromisoformat(day)
    except ValueError:
        raise Refused("There is no such day.", 404) from None
    if not datetime.date(2026, 1, 5) <= found <= now().date() + datetime.timedelta(days=60):
        raise Refused("The bell does not know this day.", 404)
    return text(site.pages.bell(found), "text/html")


@route("GET", "/c/<id>")
def credential_page(site, ask, number):
    row = site.house.credential(number)
    return Reply(site.pages.credential(row, bool(ask.session) and site.house.holds(row, ask.session["person"])), "text/html; charset=utf-8")


@route("GET", "/backstage")
def backstage_page(site, ask):
    if ask.session:
        site.backstage(ask)
    return Reply(site.pages.backstage(bool(ask.session)), "text/html; charset=utf-8")


# ---- files that other programs read

@route("GET", r"/c/<id>\.json")
def credential_file(site, ask, number):
    row = site.house.credential(number)
    doc = json.loads(row["doc"])
    if not doc.get("proof"):
        raise Refused("The holder removed this credential.", 410)
    return Reply(doc, "application/vc+ld+json", headers={"Securifu-Standing": site.house.standing(row)[0]}, shared=True)  # The document says what was. The head says whether it counts today.


@route("GET", r"/c/<id>/evidence\.json")
def credential_evidence(site, ask, number):
    return Reply(site.house.evidence(number), shared=True)


@route("GET", r"/status/(\d{1,5})")
def status_file(site, ask, number):
    number = int(number)
    start = (number - 1) * credentials.LIST_SIZE
    if not 1 <= number <= site.house.lists():
        raise Refused("There is no such list.", 404)
    return Reply(credentials.status_list(site.academy.site, site.academy.keys, number, site.house.withdrawn_slots(start, credentials.LIST_SIZE)), "application/vc+ld+json", keep=60, shared=True)


def machine(path, kind, build, keep=300, shared=True):
    @route("GET", re.escape(path))
    def show(site, ask):
        return Reply(site.made(path, lambda: build(site)), kind, keep=keep, shared=shared)


JSON, MARK, PLAIN = "application/json", "text/markdown; charset=utf-8", "text/plain; charset=utf-8"
machine("/.well-known/did.json", "application/did+json", lambda s: s.academy.keys.did_document(s.academy.site))
machine("/.well-known/jwks.json", JSON, lambda s: {"keys": [s.academy.keys.jwk()]})
machine("/.well-known/agent-card.json", JSON, lambda s: s.desk.card())
machine("/ns/v1", "application/ld+json", lambda s: credentials.context(s.academy.site))
machine("/promptbook.json", JSON, lambda s: s.academy.book.export(s.academy.site))
machine("/rules.md", MARK, lambda s: skills.rules(s.academy))
machine("/llms.txt", PLAIN, lambda s: skills.index(s.academy))
machine("/setup.md", MARK, lambda s: skills.setup(s.academy))
machine("/marketplace.json", JSON, lambda s: skills.marketplace(s.academy))
machine("/sample-evidence.json", JSON, lambda s: compliance.sample(s.house))
machine("/robots.txt", PLAIN, lambda s: f"User-agent: *\nDisallow: /app\nDisallow: /backstage\nDisallow: /enter\nDisallow: /api/\nSitemap: {s.academy.site}/sitemap.xml\n")
machine("/sitemap.xml", "application/xml; charset=utf-8", lambda s: s.pages.sitemap())


@route("GET", r"/\.well-known/security\.txt")
def security_txt(site, ask):
    until = (now() + datetime.timedelta(days=180)).strftime("%Y-%m-01T00:00:00Z")
    contact = "" if site.config.private else site.company.plans["seller"]["contact"]
    contact = contact or "security@" + site.config.host.split(":")[0]
    return text(f"Contact: {contact if ':' in contact else 'mailto:' + contact}\nExpires: {until}\nCanonical: {site.academy.site}/.well-known/security.txt\nPolicy: {site.academy.site}/trust#report\nPreferred-Languages: en\n", "text/plain")


@route("GET", r"/ns/approval/v1")
def approval_type(site, ask):
    return text(site.pages.approval_type(), "text/html")


@route("GET", r"/securifu\.pyz")
def tool_file(site, ask):
    return Reply(site.academy.tool, "application/zip", keep=300, headers={"Content-Disposition": 'attachment; filename="securifu.pyz"'})


@route("GET", r"/plugin/securi-fu-([0-9.]{5,20})\.zip")
def plugin_file(site, ask, version):
    number, raw = site.made("plugin", lambda: skills.plugin(site.academy))
    if version != number:
        return go("/marketplace.json")
    return Reply(raw, "application/zip", keep=300)


@route("GET", r"/bell\.(ics|rss|json|svg|txt)")
def bell_file(site, ask, form):
    item = bell.card(site.company, site.academy.site)
    if form == "ics":
        return Reply(bell.ics(site.company, site.academy.site), "text/calendar; charset=utf-8", keep=3600)
    if form == "rss":
        return Reply(bell.rss(site.company, site.academy.site), "application/rss+xml; charset=utf-8", keep=3600)
    if form == "svg":
        return Reply(bell.svg(item), "image/svg+xml; charset=utf-8", keep=3600, shared=True)
    if form == "txt":
        return Reply(bell.hook(item) if "hook" in ask.query else bell.reminder(item) + "\n", JSON if "hook" in ask.query else PLAIN, keep=3600)
    shape = {"slack": bell.slack, "teams": bell.teams}.get(ask.query.get("for"))
    return Reply(shape(item) if shape else item, keep=3600, shared=True)


# ---- the public API

@route("GET", "/api/v1/teachers")
def api_teachers(site, ask):
    return Reply(site.tools.call("find_teachers", {}, Caller(ask.peer))[1], keep=300, shared=True)


@route("GET", "/api/v1/teachers/<id>")
def api_teacher(site, ask, name):
    return Reply(site.tools.call("get_lesson", {"teacher": name}, Caller(ask.peer))[1], keep=300, shared=True)


@route("GET", "/api/v1/find")
def api_find(site, ask):
    text = ask.query.get("q", "")[:300]
    group = site.company.group(text)
    return Reply({"teachers": site.academy.find(text), "group": {**{key: group[key] for key in ("name", "path", "says")}, "count": len(group["docs"])} if group else None}, keep=60)


@route("GET", "/api/v1/credentials/<id>")
def api_credential(site, ask, number):
    row = site.house.credential(number)
    state, why = site.house.standing(row)
    return Reply({"id": row["id"], "teacher": row["teacher"], "edition": row["edition"], "build": row["build"], "issued": row["issued"], "until": row["until"], "state": state, "why": why}, shared=True)


@route("POST", "/api/v1/credentials/<id>/name", browser=True)
def api_credential_name(site, ask, number):
    return {"shown": site.house.show_name(number, ask.person(), ask.json().get("on") is True)}


@route("POST", "/api/v1/licence")
def api_licence(site, ask):
    return site.tools.call("check_licence", ask.json(), site.caller(ask))[1]


@route("POST", "/api/v1/findings", limit=SCAN)
def api_findings(site, ask):
    caller = site.caller(ask)
    if not caller.org:
        raise Refused("Send the key of your organisation or of a registered agent.", 401)
    return findings.record(site.house, caller.org, caller.chair or "pipeline", ask.body, agent=bool(caller.chair))


def _chair(site, ask, org=None):
    """The chair that plays: an agent with its key, a signed-in person, or nobody in particular."""
    caller = site.caller(ask)
    if caller.chair:
        return caller.chair
    session = site.auth.session(ask.cookies.get(site.cookie))
    if session and org:
        if ask.method != "GET" and ask.headers.get("origin") is None:  # A browser sends none when it only reads, and reading changes nothing.
            raise Refused("This request has no origin.", 403)
        ask.session = session
        site.open_org(ask, org)
        row = site.house.chair_of(org, session["person"])
        return row["id"] if row else None
    return None


@route("POST", "/api/v1/plays")
def api_begin(site, ask):
    doc = ask.json()
    chair = _chair(site, ask, doc.get("org"))
    return site.house.begin(str(doc.get("teacher", "")), doc.get("kind", "practice"), chair, agent=bool(ask.headers.get("authorization")), build=doc.get("build"), peer=ask.peer)


def _held(site, ask, play):
    """The chair of a play, if the caller may move for it. A practice without a chair belongs to whoever knows its id."""
    row = site.store.one("SELECT p.chair, c.org, c.person FROM plays p LEFT JOIN chairs c ON c.id=p.chair WHERE p.id=?", play)
    if not row or not row["chair"]:
        return None
    return _chair(site, ask, row["org"] if row["person"] else None)


@route("POST", "/api/v1/plays/<id>/look")
def api_look(site, ask, play):
    doc = ask.json()
    return {"text": site.house.look(play, doc.get("request"), str(doc.get("record", "")), _held(site, ask, play))}


@route("POST", "/api/v1/plays/<id>/decide")
def api_decide(site, ask, play):
    doc = ask.json()
    return site.house.decide(play, doc.get("request"), str(doc.get("move", "")), doc.get("record"), _held(site, ask, play))


def _trained(site, ask, training):
    """The chair of a training, if the caller may go on with it. One without a chair belongs to whoever knows its id."""
    row = site.store.one("SELECT t.chair, c.org, c.person FROM trainings t LEFT JOIN chairs c ON c.id=t.chair WHERE t.id=?", training)
    return _chair(site, ask, row["org"] if row["person"] else None) if row and row["chair"] else None


@route("POST", "/api/v1/trainings")
def api_train(site, ask):
    doc = ask.json()
    return site.academy.trainings.begin(str(doc.get("teacher", "")), doc.get("way", "talk"), _chair(site, ask, doc.get("org")), agent=bool(ask.headers.get("authorization")), peer=ask.peer)


@route("GET", "/api/v1/trainings/<id>")
def api_training(site, ask, training):
    return site.academy.trainings.view(training, _trained(site, ask, training))


@route("POST", "/api/v1/trainings/<id>/say", limit=SMALL)
def api_say(site, ask, training):
    return site.academy.trainings.say(training, ask.json(), _trained(site, ask, training), ask.peer)


@route("POST", "/api/v1/trainings/<id>/did", limit=SMALL)
def api_did(site, ask, training):
    return site.academy.trainings.did(training, ask.json(), _trained(site, ask, training), ask.peer)


# ---- MCP, A2A and SCIM

@route("POST", r"/mcp(?:/<id>)?", limit=SCAN)
def mcp_post(site, ask, name=None):
    caller = site.caller(ask)
    if not caller.chair and not caller.org and not site.store.allow(f"mcp:{ask.peer}", 600, 600):
        raise Refused("Too many requests. Wait a few minutes or use a key.", 429)
    server = Server(site.academy, teacher=the_teacher(site, name)["id"]) if name else site.mcp
    status, headers, body = server.http("POST", ask.headers, ask.body, caller)
    return Reply(body, headers.pop("Content-Type"), status, headers=headers)


@route("GET", r"/mcp(?:/<id>)?")
def mcp_get(site, ask, name=None):
    if "text/html" in ask.headers.get("accept", ""):
        return go(f"/agents{f'?teacher={name}' if name in site.company.teachers else ''}#connect")
    status, headers, body = site.mcp.http("GET", ask.headers, b"", Caller(ask.peer))
    return Reply(body, headers.pop("Content-Type"), status, headers=headers)


@route("POST", r"/a2a(?:/<id>)?", limit=SCAN)
def a2a_post(site, ask, name=None):
    caller = site.caller(ask)
    if not caller.chair and not caller.org and not site.store.allow(f"a2a:{ask.peer}", 300, 600):
        raise Refused("Too many requests. Wait a few minutes or use a key.", 429)
    status, headers, body = site.desk.http(ask.headers, ask.body, caller, the_teacher(site, name) if name else None)
    return Reply(body, headers.pop("Content-Type"), status, headers=headers)


def scim(site, ask, path):
    kind, _, token = ask.headers.get("authorization", "").partition(" ")
    row = site.house.key(token.strip()) if kind.lower() == "bearer" else None
    if not row or row["scope"] != "scim" or not site.house.limits(row["org"]).get("sso"):
        raise Refused("Send the directory key of your organisation.", 401)
    status, doc = site.scim.http(ask.method, path, ask.query, ask.body, row["org"])
    return Reply(dump(doc) if doc is not None else b"", "application/scim+json", status)


for _method in ("GET", "POST", "PUT", "PATCH", "DELETE"):
    route(_method, r"/scim/v2(/.{0,200})", limit=SMALL)(scim)


# ---- signing in

MORNING = 1200  # Ways in from one address in ten minutes. A whole company comes in behind one address at nine o’clock, and a link or a passkey cannot be guessed anyway.


@route("POST", "/api/v1/login")
def login(site, ask):
    doc = ask.json()
    link = site.auth.ask(doc.get("email"), ask.peer, doc.get("tell") is True)
    site.post()
    return {"sent": True, **({"link": link} if link else {})}


@route("POST", "/api/v1/enter")
def enter(site, ask):
    if not site.store.allow(f"enter:{ask.peer}", MORNING, 600):
        raise Refused("Too many tries. Wait a few minutes.", 429)
    return Reply({"ok": True}, headers={"Set-Cookie": site.session_cookie(site.auth.enter(ask.json().get("token", ""), site.auth.session(ask.cookies.get(site.cookie)), ask.cookies.get(site.way)))})


@route("POST", "/api/v1/leave", browser=True)
def leave(site, ask):
    if ask.session:
        site.auth.leave(ask.cookies[site.cookie], bool(ask.json().get("everywhere")))
    return Reply({"ok": True}, headers={"Set-Cookie": site.session_cookie("", 0)})


@route("POST", "/api/v1/passkeys/ask")
def passkey_ask(site, ask):
    if not site.store.allow(f"enter:{ask.peer}", MORNING, 600):
        raise Refused("Too many tries. Wait a few minutes.", 429)
    return site.auth.passkey_ask()


@route("POST", "/api/v1/passkeys/enter")
def passkey_enter(site, ask):
    return Reply({"ok": True}, headers={"Set-Cookie": site.session_cookie(site.auth.passkey_enter(ask.json()))})


@route("POST", "/api/v1/passkeys/new", browser=True)
def passkey_new(site, ask):
    ask.fresh()
    return site.auth.passkey_new(ask.session)


@route("POST", "/api/v1/passkeys/save", browser=True)
def passkey_save(site, ask):
    ask.fresh()
    doc = ask.json()
    site.auth.passkey_save(ask.session, doc, doc.get("name", "Passkey"))
    return {"ok": True}


@route("POST", "/api/v1/passkeys/drop", browser=True)
def passkey_drop(site, ask):
    ask.fresh()
    site.auth.passkey_drop(ask.session, ask.json().get("id"))
    return {"ok": True}


@route("GET", "/sso/back")
def sso_back(site, ask):
    name = "__Host-sso" if site.config.live else "sso"
    token = site.sso.finish(ask.query, ask.cookies.get(name))
    return go("/app", **{"Set-Cookie": site.session_cookie(token)})


@route("GET", "/sso/<id>")
def sso_start(site, ask, org):
    if not site.store.allow(f"sso:{ask.peer}", MORNING, 600):
        raise Refused("Too many tries. Wait a few minutes.", 429)
    url, state = site.sso.start(org)
    name = "__Host-sso" if site.config.live else "sso"
    return go(url, **{"Set-Cookie": f"{name}={state}; Path=/; HttpOnly; SameSite=Lax; Max-Age=600" + ("; Secure" if site.config.live else "")})


@route("GET", "/with/<id>")
def with_start(site, ask, service):
    if not site.store.allow(f"sso:{ask.peer}", MORNING, 600):
        raise Refused("Too many tries. Wait a few minutes.", 429)
    person = None
    if ask.query.get("for") == "me":  # Somebody who is signed in adds a way in. That needs a fresh sign-in, like a new passkey.
        ask.session = site.auth.session(ask.cookies.get(site.cookie))
        ask.fresh()
        person = ask.session["person"]
    url, state = site.doors.start(service, person)
    return go(url, **{"Set-Cookie": site.way_cookie(state)})


@route("GET", "/with/<id>/back")
def with_back(site, ask, service):
    token, word = site.doors.finish(service, ask.query, ask.cookies.get(site.way), site.auth.session(ask.cookies.get(site.cookie)))
    site.post()
    if token:
        return go("/app", **{"Set-Cookie": site.session_cookie(token)})
    return go("/app#settings" if word == "connected" else "/app?mail" if word == "sent" else word)


@route("POST", "/api/v1/me/doors/drop", browser=True)
def door_drop(site, ask):
    ask.fresh()
    site.doors.untie(ask.json().get("service"), ask.session["person"])
    return {"ok": True}


# ---- the house of a signed-in person

@route("GET", "/api/v1/me")
def me(site, ask):
    person = ask.person()
    orgs = [row for row in site.house.orgs_of(person) if not ask.session.org or row["id"] == ask.session.org]
    keys = [] if ask.session.org else [dict(row) for row in site.store.all("SELECT id, name, created, used FROM passkeys WHERE person=? ORDER BY created", person)]
    owner = not ask.session.org and (ask.session["email"] in site.config.owners or (not site.config.live and not site.config.owners))
    return {"id": person, "name": ask.session["name"], "email": ask.session["email"], "fresh": ask.session.fresh, "sso": bool(ask.session.org), "passkeys": keys, "doors": [] if ask.session.org else site.doors.show(person), "backstage": owner,
            "calls": len(site.house.to_call(person, ask.session.org)), "sale": site.billing.ready(), "tell": bool(site.store.one("SELECT tell FROM people WHERE id=?", person)["tell"]), "today": bell.card(site.company, site.academy.site),
            "orgs": [{"id": row["id"], "name": row["name"], "plan": row["plan"], "role": row["role"], "exams": bool(site.house.limits(row)["exams"]),
                      **({"start": f"/sso/{row['id']}"} if site.sso.closed(row["id"], ask.session, row["role"]) else {})} for row in orgs]}


@route("GET", "/api/v1/me/lights")
def me_lights(site, ask):
    """The brightest light of each teacher over all chairs of a person."""
    out = {}
    for row in site.store.all("SELECT id, org FROM chairs WHERE person=? AND left IS NULL", ask.person()):
        if not ask.session.org or row["org"] == ask.session.org:
            for name, level in site.house.lights(row["id"]).items():
                out[name] = max(level, out.get(name, 0))
    return out


@route("POST", "/api/v1/me", browser=True)
def me_change(site, ask):
    person, name = ask.person(), clean(ask.json().get("name"), 80, "The name")
    if ask.session.org:
        raise Refused("Your organisation keeps your name here. Sign in with your own link to change your own.", 403)
    with site.store.tx() as db:
        db.execute("UPDATE people SET name=? WHERE id=?", (name, person))
    return {"ok": True}


@route("POST", "/api/v1/me/member", browser=True)
def me_member(site, ask):
    """The code for members of a club, such as OWASP."""
    person = ask.person()
    if ask.session.org or site.config.private or not site.company.plans.get("members"):
        raise Refused("There is nothing here.", 404)
    return {"until": site.house.use_code(person, clean(ask.json().get("code"), 60, "The code"))}


@route("POST", "/api/v1/me/tell", browser=True)
def me_tell(site, ask):
    site.auth.wish(ask.person(), ask.json().get("on") is True)
    return {"ok": True}


@route("POST", "/api/v1/me/address", browser=True)
def me_address(site, ask):
    ask.fresh()
    link = site.auth.move(ask.session, ask.json().get("email"))
    site.post()
    return {"sent": True, **({"link": link} if link else {})}


@route("GET", r"/api/v1/me\.json")
def me_file(site, ask):
    """Everything that we hold about a person, as one file."""
    person = ask.person()
    if ask.session.org:
        raise Refused("Sign in with your own link to get this file.", 403)
    chairs = [dict(row) for row in site.store.all("SELECT * FROM chairs WHERE person=? OR keeper=?", person, person)]
    names = [row["id"] for row in chairs]
    marks = ",".join("?" * len(names)) or "''"
    doc = {"about": "Everything that Securi Fu holds about you.", "made": stamp(), "person": dict(site.store.one("SELECT id, email, name, created FROM people WHERE id=?", person)),
           "memberships": [dict(row) for row in site.store.all("SELECT m.org, o.name, m.role, m.created, m.active FROM members m JOIN orgs o ON o.id=m.org WHERE m.person=?", person)],
           "chairs": [{key: value for key, value in row.items() if key != "build"} for row in chairs],
           "plays": [dict(row) for row in site.store.all(f"SELECT id, chair, teacher, edition, kind, created, finished, passed, right_ FROM plays WHERE chair IN ({marks}) ORDER BY created", *names)],
           "trainings": [dict(row) for row in site.store.all(f"SELECT id, chair, teacher, edition, way, created, done FROM trainings WHERE chair IN ({marks}) ORDER BY created", *names)],
           "credentials": [json.loads(row["doc"]) for row in site.store.all(f"SELECT doc FROM credentials WHERE chair IN ({marks}) ORDER BY issued", *names)],
           "calls": [dict(row) for row in site.store.all("SELECT play, trusted, doubted, matched, created FROM calls WHERE person=?", person)],
           "passkeys": [dict(row) for row in site.store.all("SELECT name, created, used FROM passkeys WHERE person=?", person)],
           "accounts": [dict(row) for row in site.store.all("SELECT service, number, created, used FROM identities WHERE person=?", person)],
           "licences": [{"org": row["id"], **found} for row in site.house.orgs_of(person) if row["role"] == "owner" and (found := json.loads(row["settings"]).get("member"))]}
    return Reply(json.dumps(doc, ensure_ascii=False, indent=1), headers={"Content-Disposition": 'attachment; filename="securi-fu-my-records.json"'})


@route("POST", "/api/v1/me/close", browser=True)
def me_close(site, ask):
    person = ask.fresh()
    if ask.json().get("sure") != ask.session["email"]:
        raise Refused("Type your email address to confirm.")
    for org in site.house.ending(person):
        site.billing.must_be_over(org)
    site.house.close_account(person)
    site.post()
    return Reply({"ok": True}, headers={"Set-Cookie": site.session_cookie("", 0)})


@route("POST", "/api/v1/orgs", browser=True)
def org_new(site, ask):
    person = ask.person()
    if ask.session.org or site.config.private:
        raise Refused("This is not possible here.", 403)
    if len(site.house.orgs_of(person)) >= 10:
        raise Refused("Ten organisations are enough. Write to us if you need more.")
    return {"id": site.house.create_org(person, ask.json().get("name"))}


def changed_lessons(site, chair):
    """Lessons that a chair has passed and that changed since then, with what changed."""
    out = []
    for row in site.store.all("SELECT teacher, MAX(edition) AS edition FROM plays WHERE chair=? AND passed=1 AND kind='exam' GROUP BY teacher", chair):
        doc = site.company.teachers.get(row["teacher"])
        if doc and doc["edition"]["number"] > row["edition"]:
            notes = [json.loads(item["entry"]) for item in site.store.all("SELECT entry FROM book WHERE teacher=? AND edition>? ORDER BY edition", row["teacher"], row["edition"])]
            notes = [note for note in notes if note["kind"] in ("lesson", "rollback")]
            if notes:
                out.append({"teacher": row["teacher"], "passed": row["edition"], "now": doc["edition"]["number"], "notes": [note["note"] for note in notes][-3:]})
    return out


@route("GET", "/api/v1/orgs/<id>")
def org_show(site, ask, org):
    """All that the app shows for one organisation, cut to the role of the person who asks."""
    person = site.open_org(ask, org)
    row, role, limits = site.house.org(org), site.house.role(org, person), site.house.limits(org)
    lead, seen = role in ("owner", "manager"), site.house.overview(org)
    alone = not site.store.one("SELECT 1 FROM members WHERE org=? AND person<>? AND active=1", org, person)
    mine = site.house.chair_of(org, person)
    chairs = [item for item in seen["chairs"] if lead or item["person"] == person or item["keeper"] == person]
    for item in chairs:
        item["lights"] = {name: level for name, level in site.house.lights(item["id"]).items() if level}  # Half of this page would be zeros in a house with a thousand people.
        if item["kind"] == "agent":
            item["keys"] = [dict(key) for key in site.store.all("SELECT id, name, created, expires, used FROM apikeys WHERE chair=? AND revoked IS NULL AND expires>? ORDER BY created", item["id"], stamp())]
    out = {"org": {"id": org, "name": row["name"], "plan": row["plan"], "live": site.company.plan(row["plan"])["limits"] == limits, "until": row["paid_until"], "customer": bool(row["customer"]), "member": site.house.member(row)}, "role": role, "alone": alone, "limits": limits,
           "used": seen["used"], "room": seen["room"], "staff": seen["staff"], "agents": seen["agents"], "chairs": chairs,
           "me": {"chair": mine["id"], "lights": site.house.lights(mine["id"]), "tasks": site.house.assignments(org, mine["id"], True), "changed": changed_lessons(site, mine["id"])} if mine else None,
           "calls": [item for item in site.house.to_call(person, org) if any(chair["id"] == item["chair"] for chair in chairs)]}
    if lead and limits.get("team"):
        out.update(team={key: seen[key] for key in ("assigned", "done", "late", "teachers")}, today=bell.chair_today(site.house, org), findings=findings.summary(site.house, org), map=compliance.coverage(site.house, org),
                   trust=site.house.trust(org),
                   left=[dict(item) for item in site.store.all("SELECT c.id, c.left, p.name, p.email FROM chairs c JOIN faces p ON p.org=c.org AND p.person=c.person WHERE c.org=? AND c.kind='person' AND c.left IS NOT NULL ORDER BY c.left DESC LIMIT 50", org)])
    if role == "owner":
        out["keys"] = [dict(key) for key in site.store.all("SELECT id, scope, name, created, expires, used FROM apikeys WHERE org=? AND chair IS NULL AND revoked IS NULL AND expires>? ORDER BY created", org, stamp())]
        if limits.get("sso"):
            out["sso"] = site.sso.show(org)
    return out


def act(name):
    """A step inside an organisation: a POST with a JSON object from our own page."""
    def keep(work):
        @route("POST", f"/api/v1/orgs/<id>/{name}", browser=True)
        def run(site, ask, org):
            person = site.open_org(ask, org)
            out = work(site, ask, org, person, ask.json())
            return {"ok": True, **(out or {})}
        return work
    return keep


def words(value, most=2000):
    """A list of identifiers from the page."""
    if not isinstance(value, list) or not value or len(value) > most or not all(isinstance(item, str) for item in value):
        raise Refused("Choose at least one.")
    return value


@act("rename")
def org_rename(site, ask, org, person, doc):
    site.house.rename(org, person, doc.get("name"))


@act("members")
def member_add(site, ask, org, person, doc):
    if doc.get("role", "member") != "member":
        ask.fresh()
    if not site.store.allow(f"invite:{org}", max(300, 2 * (site.house.room(org) + site.house.room(org, "staff"))), 86400):
        raise Refused("That is a lot of invitations for one day. Continue tomorrow or connect your directory.", 429)
    address = doc.get("email")
    site.house.add_member(org, person, address, doc.get("name", ""), doc.get("role", "member"), staff=doc.get("staff") if isinstance(doc.get("staff"), bool) else None)
    mail.queue(site.store, address, "A chair is waiting for you", f"{ask.session['name'] or ask.session['email']} has a chair for you at Securi Fu, in the organisation {site.house.org(org)['name']}.\n\n"
               f"You learn security there with short scenes, a few minutes at a time. Sign in with this address:\n{site.academy.site}/app")
    site.post()


@act("members/role")
def member_role(site, ask, org, person, doc):
    ask.fresh()
    site.house.set_role(org, person, doc.get("person"), doc.get("role"))


@act("members/chair")
def member_chair(site, ask, org, person, doc):
    site.house.change_chair(org, person, doc.get("chair"), doc.get("staff") is True)


@act("members/remove")
def member_remove(site, ask, org, person, doc):
    if doc.get("person") == person:
        raise Refused("You can leave this organisation in the settings.")
    site.house.remove_member(org, person, doc.get("person"))


@act("leave")
def org_leave(site, ask, org, person, doc):
    ask.fresh(org)
    for ends in site.house.ending(person, org):
        site.billing.must_be_over(ends)
    site.house.leave(org, person)
    site.post()


@act("members/forget")
def member_forget(site, ask, org, person, doc):
    ask.fresh(org)
    site.house.forget(org, person, doc.get("chair"))


@act("agents")
def agent_add(site, ask, org, person, doc):
    ask.fresh(org)
    chair, token = site.house.seat_agent(org, person, doc.get("name"), doc.get("about", ""), doc.get("build"), doc.get("keeper"))
    return {"chair": chair, "key": token}


@act("agents/build")
def agent_build(site, ask, org, person, doc):
    site.house.may_run(person, site.house.chair(doc.get("chair"), org))
    return {"digest": site.house.set_build(doc.get("chair"), doc.get("build"), person)}


@act("agents/key")
def agent_key(site, ask, org, person, doc):
    ask.fresh(org)
    row = site.house.chair(doc.get("chair"), org)
    if row["kind"] != "agent" or row["left"]:
        raise Refused("There is no such agent.", 404)
    site.house.may_run(person, row)
    return {"key": site.house.new_key(org, person, "agent", doc.get("name") or row["name"], row["id"])}


@act("agents/keeper")
def agent_keeper(site, ask, org, person, doc):
    chair, keeper = doc.get("chair"), doc.get("keeper")
    changed = site.house.hand_over(org, person, chair, keeper)
    if changed and keeper != person:
        name, to = site.house.chair(chair)["name"], site.store.one("SELECT email FROM faces WHERE org=? AND person=?", org, keeper)["email"]
        mail.queue(site.store, to, "You keep an agent now", f"{ask.session['name'] or ask.session['email']} has made you the keeper of {name}, in the organisation {site.house.org(org)['name']}. "
                   f"A keeper answers for what an agent does.\n\nIts old keys have stopped. Make a new one here:\n{site.academy.site}/app#agents")
        site.post()
    return {"changed": changed}


@act("agents/release")
def agent_release(site, ask, org, person, doc):
    site.house.release_chair(org, person, doc.get("chair"))


@act("keys")
def key_add(site, ask, org, person, doc):
    ask.fresh()
    if doc.get("scope") not in ("org", "scim"):
        raise Refused("Choose what the key is for.")
    return {"key": site.house.new_key(org, person, doc["scope"], doc.get("name") or {"org": "Pipeline", "scim": "Directory"}[doc["scope"]])}


@act("keys/drop")
def key_drop(site, ask, org, person, doc):
    site.house.revoke_key(org, person, doc.get("key"))


@act("assign")
def assign(site, ask, org, person, doc):
    chairs, teachers, needs = words(doc.get("chairs")), words(doc.get("teachers"), 40), doc.get("needs", "exam")
    at = stamp()
    count = site.house.assign(org, person, chairs, teachers, doc.get("days", 30), doc.get("reason", ""), doc.get("repeat", 0), needs, at)
    return {"count": count, "at": at, "again": site.house.lately(org, at), "lighter": site.house.lighter(org, chairs[:2000], teachers) if needs == "exam" else 0}


@act("assign/back")
def assign_back(site, ask, org, person, doc):
    if isinstance(doc.get("at"), str):
        gone, asleep = site.house.take_back(org, person, at=doc["at"])
    else:
        gone, asleep = site.house.take_back(org, person, words(doc.get("chairs")), words(doc.get("teachers"), 40), yearly=doc.get("yearly") is True)
    return {"count": gone, "asleep": asleep}


@act("sso")
def sso_save(site, ask, org, person, doc):
    ask.fresh()
    site.sso.save(org, person, doc.get("issuer"), doc.get("client"), doc.get("secret"), doc.get("domains"), bool(doc.get("join")), bool(doc.get("only")))


@act("checkout")
def checkout(site, ask, org, person, doc):
    return {"url": site.billing.checkout(org, person, ask.session["email"], doc.get("plan"), doc.get("people", 1), bool(doc.get("yearly")), doc.get("staff", 0))}


@act("chairs")
def chairs_change(site, ask, org, person, doc):
    ask.fresh(org)
    site.billing.change(org, person, doc.get("people"), doc.get("staff", 0))


@act("portal")
def portal(site, ask, org, person, doc):
    return {"url": site.billing.portal(org, person)}


@route("POST", "/api/v1/orgs/<id>/findings", limit=SCAN, browser=True)
def org_findings(site, ask, org):
    return findings.record(site.house, org, site.open_org(ask, org, "owner", "manager"), ask.body)


@route("GET", r"/api/v1/orgs/<id>/offline\.zip")
def org_offline(site, ask, org):
    """The whole house for a computer without a network. Whoever takes it along owns the house in it."""
    person = site.open_org(ask, org)
    if not site.house.limits(org)["exams"]:
        raise Refused("The offline edition is part of every paid plan.", 402)
    if not site.store.allow(f"offline:{person}", 6, 86400):
        raise Refused("Six downloads are enough for one day.", 429)
    with site.store.tx():
        site.store.note(org, person, "offline.taken", org)
    return Reply(offline.pack(site.academy, ask.session["email"]), "application/zip", headers={"Content-Disposition": f'attachment; filename="securi-fu-offline-{__version__}.zip"'})


@route("GET", r"/api/v1/orgs/<id>/evidence\.(json|csv)")
def org_evidence(site, ask, org, form):
    site.open_org(ask, org, "owner", "manager")
    if not site.house.limits(org).get("team"):
        raise Refused("Evidence packs are part of the Business plan.", 402)
    since, until = (value if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value or "") else None for value in (ask.query.get("since"), ask.query.get("until")))
    made = compliance.pack(site.house, org, since and since + "T00:00:00Z", until and until + "T23:59:59Z")
    with site.store.tx():
        site.store.note(org, ask.person(), "evidence.made", org, digest=made["digest"])
    body, kind = (compliance.sheet(made), "text/csv; charset=utf-8") if form == "csv" else (json.dumps(made, ensure_ascii=False, indent=1), JSON)
    return Reply(body, kind, headers={"Content-Disposition": f'attachment; filename="securi-fu-evidence-{stamp()[:10]}.{form}"'})


@route("GET", "/api/v1/calls/<id>")
def call_show(site, ask, play):
    return site.house.call_sheet(play, ask.person(), ask.session.org)


@route("POST", "/api/v1/calls/<id>", browser=True)
def call_make(site, ask, play):
    return site.house.call(play, ask.person(), ask.json().get("guesses"), ask.session.org)


@route("POST", "/stripe")
def stripe(site, ask):
    return {"done": site.billing.hook(ask.body, ask.headers.get("stripe-signature"))}


# ---- backstage: where the owners of the academy answer the teachers

@route("GET", "/api/v1/backstage")
def stage_door(site, ask):
    site.backstage(ask)
    growth = site.academy.growth
    rows, titles = [dict(row) for row in site.store.all("SELECT * FROM proposals ORDER BY state<>'waiting', created DESC LIMIT 90")], {row["url"]: row["title"] for row in site.store.all("SELECT url, title FROM news")}
    for row in rows:
        doc, live = json.loads(row.pop("doc")), site.company.teachers.get(row["teacher"])
        row.update({key: json.loads(row[key]) if row[key] else None for key in ("changed", "checks", "examiner")})
        label = site.company.training(doc)
        row.update(name=doc["name"], mins=doc["mins"], subject=label["subject"], type=label["kind"]["name"], says=label["why"], whom=label["who"], goal=doc["goal"], picture=site.pages.drawing(doc["id"]), place=list(site.company.programme["teachers"]).index(doc["id"]) if doc["id"] in site.company.programme["teachers"] else 999, sources=[{"url": url, "title": titles.get(url) or urlsplit(url).hostname} for url in json.loads(row["sources"])])
        row["parts"] = [{"path": path, "old": _part(live, path), "new": _part(doc, path)} for path in row["changed"]] if row["state"] == "waiting" else []
    return {"proposals": rows, "levels": {name: growth.level(name) for name in site.company.teachers}, "wanted": growth.wanted(), "author": bool(site.academy.author), "tick": site.store.meta("last_tick"),
            "feeds": [dict(row) for row in site.store.all("SELECT id, checked, error, found FROM feeds ORDER BY id")],
            "news": [{**dict(row), "teachers": json.loads(row["teachers"])} for row in site.store.all("SELECT source, url, title, published, teachers, state, note FROM news ORDER BY published DESC LIMIT 40")],
            "houses": [dict(row) for row in site.store.all("""SELECT o.id, o.name, o.plan, o.chairs, o.staff, o.paid_until, (SELECT COUNT(*) FROM chairs c WHERE c.org=o.id AND c.kind='person' AND c.left IS NULL) AS used
                FROM orgs o WHERE o.plan<>'community' AND o.state='open' ORDER BY o.created DESC LIMIT 200""")],
            "club": {**{key: value for key, value in json.loads(site.store.meta("club") or "{}").items() if key != "code"}, "name": site.company.plans["members"]["club"], "members": site.store.one("SELECT COUNT(*) AS n FROM orgs WHERE state='open' AND settings LIKE '%\"member\"%'")["n"]} if site.company.plans.get("members") else None,
            "waiting": site.store.one("SELECT COUNT(*) AS n FROM people WHERE tell IS NOT NULL AND closed IS NULL")["n"], "count": {"people": site.store.one("SELECT COUNT(*) AS n FROM people WHERE closed IS NULL")["n"], "agents": site.store.one("SELECT COUNT(*) AS n FROM chairs WHERE kind='agent' AND left IS NULL")["n"],
                      "plays": site.store.one("SELECT COUNT(*) AS n FROM plays WHERE finished IS NOT NULL")["n"], "credentials": site.store.one("SELECT COUNT(*) AS n FROM credentials WHERE revoked IS NULL")["n"]}}


@route("GET", "/api/v1/backstage/check")
def stage_check(site, ask):
    """What is still missing before the house may open. It plays every scene and knocks at other doors, so it comes after the page and not with it."""
    site.backstage(ask)
    return {"launch": [{"level": level, "text": words_} for level, words_ in launch.check(site.config, site.academy.growth, site.prices, pays=site.billing.look)]}


def _part(doc, path):
    for step in path.split("."):
        doc = doc.get(step) if isinstance(doc, dict) else None
    return doc


def behind(name):
    def keep(work):
        @route("POST", f"/api/v1/backstage/{name}", browser=True)
        def run(site, ask):
            person = site.backstage(ask)
            if name != "tick":
                ask.fresh()
            return {"ok": True, **(work(site, ask, person, ask.json()) or {})}
        return work
    return keep


@behind("seat")
def stage_seat(site, ask, person, doc):
    """One yes for several new teachers. Each of them is checked and signed on its own, and what does not fit is named."""
    out, trouble = [], []
    for key in words(doc.get("proposals"), 60):
        row = site.store.one("SELECT teacher, kind FROM proposals WHERE id=? AND state='waiting'", key)
        if not row or row["kind"] != "new":
            trouble.append("One of them is not waiting any more.")
            continue
        try:
            site.academy.growth.decide(key, person, True)
            out.append(row["teacher"])
        except Refused as problem:
            trouble.append(f"{row['teacher']}: {problem}")
    return {"seated": out, "trouble": trouble}


@behind("code")
def stage_code(site, ask, person, doc):
    if not site.company.plans.get("members"):
        raise Refused("There is no club here.", 404)
    return {"code": site.house.club_code(person)}


@behind("decide")
def stage_decide(site, ask, person, doc):
    return {"state": site.academy.growth.decide(doc.get("proposal"), person, doc.get("yes") is True, str(doc.get("reason", "")))}


@behind("level")
def stage_level(site, ask, person, doc):
    if doc.get("level") not in (0, 1, 2):
        raise Refused("Choose a level.")
    site.academy.growth.set_level(the_teacher(site, doc.get("teacher"))["id"], doc["level"], person)


@behind("rollback")
def stage_rollback(site, ask, person, doc):
    if not isinstance(doc.get("edition"), int):
        raise Refused("Choose the first edition that has to go.")
    done = site.academy.roll_back(the_teacher(site, doc.get("teacher"))["id"], person, clean(doc.get("reason"), 200, "The reason"), doc["edition"])
    site.post()
    return {"credentials": len(done["credentials"])}


@behind("withdraw")
def stage_withdraw(site, ask, person, doc):
    site.house.withdraw(doc.get("credential"), person, doc.get("reason"))


@behind("plan")
def stage_plan(site, ask, person, doc):
    """For customers who pay by invoice."""
    people, staff = doc.get("people"), doc.get("staff", 0)
    if not all(type(number) is int and 0 <= number <= 100_000 for number in (people, staff)) or not people or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(doc.get("until", ""))):
        raise Refused("Enter the number of chairs and an end date.")
    site.house.org(doc.get("org"))
    used, more = site.house.used(doc["org"]), site.house.used(doc["org"], "staff")
    if (people < used or staff < more) and doc.get("plan") != "community":
        raise Refused(f"This house has {used} people with full chairs and {more} with staff chairs. Enter at least as many, or its exams stay closed.")
    site.house.set_plan(doc["org"], doc.get("plan"), people, person, paid_until=doc["until"] + "T23:59:59Z", staff=staff)


@behind("tick")
def stage_tick(site, ask, person, doc):
    if not site.store.allow("tick", 6, 3600):
        raise Refused("The teachers have just read the news. Try again later.", 429)
    report = site.academy.tick()
    return {"report": {key: value for key, value in report.items() if key != "feeds"}, "feeds": report["feeds"]}


# ---- running it

class _Server(socketserver.ThreadingMixIn, WSGIServer):
    daemon_threads = True


class _Quiet(WSGIRequestHandler):
    def log_message(self, form, *values):
        """No addresses in the log."""


def warm(academy):
    """The ears need half a second to open. This happens next to the first requests, so that nobody waits for it."""
    threading.Thread(target=lambda: academy.ears, daemon=True).start()


def serve(academy, host="127.0.0.1", port=8140):
    """The small server for your own machine. In public, gunicorn runs `securifu.wsgi:app` behind Caddy."""
    warm(academy)
    try:
        server = make_server(host, port, Site(academy), _Server, _Quiet)
    except OSError as problem:
        raise SystemExit(f"Port {port} cannot be used: {problem.strerror}. Choose another one with --port.") from None
    with server:
        print(f"Securi Fu is open at http://{'localhost' if host == '127.0.0.1' else host}:{port}\nThe data live in {academy.config.data}. Stop with Ctrl+C.")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
