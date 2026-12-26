"""Outgoing mail: written to the outbox first and sent by the daily round or right away."""

import contextlib
import email.message
import email.utils
import json
import smtplib
import ssl
import sys
import time
import urllib.error
import urllib.request

from .store import later, new_id, stamp


MOST, HOLD = 100, 5  # Mails in one go, and the minutes in which nobody else takes the same ones.


def queue(store, to, subject, body, until=None):
    """Put one mail into the outbox. Plain text only, so there is nothing to track and nothing to hide. After `until` it is not sent any more."""
    key = new_id("ma")
    with store.tx() as db:
        db.execute("INSERT INTO outbox(id,to_,subject,body,created,until) VALUES(?,?,?,?,?,?)", (key, to, " ".join(subject.split())[:150], body, stamp(), until))
    return key


def _take(store):
    """The mails whose time has come, new ones first."""
    with store.tx() as db:
        rows = db.execute("SELECT * FROM outbox WHERE sent IS NULL AND tries<5 AND next<=? AND (until IS NULL OR until>?) ORDER BY tries, created LIMIT ?", (stamp(), stamp(), MOST)).fetchall()
        db.executemany("UPDATE outbox SET next=? WHERE id=?", [(later(minutes=HOLD), row["id"]) for row in rows])
    return rows


class Door:
    """The way out through the machine that runs us, for example a Worker at Cloudflare. It takes one mail as JSON and wants no password."""

    def __init__(self, address):
        self.address, self.line, self.gone = address, urllib.request.build_opener(urllib.request.ProxyHandler({})), None
        self.line.open(address, timeout=20).close()

    def send_message(self, message, to_addrs):
        body = {"from": str(message["From"]), "to": to_addrs[0], "subject": str(message["Subject"]), "text": message.get_content(), "headers": {"Auto-Submitted": message["Auto-Submitted"]}}
        try:
            self.line.open(urllib.request.Request(self.address, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=20).close()
        except OSError as problem:
            if isinstance(problem, urllib.error.HTTPError) and problem.code < 500:  # It does not like this mail. The next one may go.
                raise smtplib.SMTPResponseException(problem.code, problem.read(200)) from None
            self.gone = problem
            raise

    def rset(self):
        """A door that is shut stays shut for the others, so none of them loses a try."""
        if self.gone:
            raise self.gone


@contextlib.contextmanager
def _line(config):
    """A line to the mail server that lets us in. Port 465 is encrypted from the first byte, every other port after STARTTLS."""
    if config.mail_door:
        yield Door(config.mail_door)
        return
    where = (config.smtp_host, config.smtp_port, config.host.split(":")[0])  # We greet with the name of the house. Otherwise smtplib asks the DNS for the name of this machine.
    context = ssl.create_default_context()
    with smtplib.SMTP_SSL(*where, timeout=20, context=context) if config.smtp_port == 465 else smtplib.SMTP(*where, timeout=20) as line:
        if config.smtp_port != 465:
            line.starttls(context=context)
        if config.smtp_user:
            line.login(config.smtp_user, config.smtp_password)
        yield line


def knock(config):
    """What stands between us and the mail server. An empty text means that it lets us in."""
    try:
        with _line(config):
            return ""
    except (OSError, smtplib.SMTPException) as problem:
        return f"{type(problem).__name__}: {problem}"


def _letter(row, config):
    message = email.message.EmailMessage()
    message["From"], message["To"], message["Subject"] = config.mail_from, row["to_"], row["subject"]
    message["Date"], message["Message-ID"] = email.utils.localtime(), email.utils.make_msgid(domain=config.host.split(":")[0])
    message["Auto-Submitted"] = "auto-generated"
    message.set_content(row["body"] + f"\n\nSecuri Fu · {config.site}\n")
    return message


def send(store, config):
    """Send what is waiting. The text is deleted once it is sent. The log says when it fails, but never to whom.

    A mail that fails is tried again after 1, 5, 25 minutes, 2 hours and 10 hours, and holds up no other mail. When the server cannot be used at all, no mail loses a try."""
    rows, done, begun = _take(store) if config.mails else [], 0, time.monotonic()
    if not rows:
        return 0
    try:
        with _line(config) as line:
            while rows and time.monotonic() - begun < HOLD * 30:
                row, problem = rows.pop(0), None
                try:
                    line.send_message(_letter(row, config), to_addrs=[row["to_"]])
                    done += 1
                except Exception as found:  # noqa: BLE001  Whatever is wrong with one mail, the others still go.
                    problem = found
                with store.tx() as db:
                    if problem is None:
                        db.execute("UPDATE outbox SET sent=?, error=NULL, body='' WHERE id=?", (stamp(), row["id"]))
                    else:
                        name = f"{type(problem).__name__} {getattr(problem, 'smtp_code', '')}".strip()
                        print(f"One mail was not taken: {name}", file=sys.stderr, flush=True)
                        db.execute("UPDATE outbox SET tries=tries+1, next=?, error=? WHERE id=?", (later(minutes=5 ** row["tries"]), name, row["id"]))
                if problem is not None:
                    line.rset()  # Clears what a broken mail left behind. A line that is gone ends here.
    except OSError as problem:  # Also every error of smtplib.
        print(f"The mail server cannot be used: {type(problem).__name__}. See: securifu check", file=sys.stderr, flush=True)
    with store.tx() as db:
        db.executemany("UPDATE outbox SET next=? WHERE id=?", [(later(minutes=1), row["id"]) for row in rows])
    return done
