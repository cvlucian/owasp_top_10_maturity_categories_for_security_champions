"""Outgoing mail: written to the outbox first and sent by the daily round or right away."""

import contextlib
import email.message
import email.utils
import smtplib
import ssl
import sys

from .store import later, new_id, stamp


def queue(store, to, subject, body):
    """Put one mail into the outbox. Plain text only, so there is nothing to track and nothing to hide."""
    key = new_id("ma")
    with store.tx() as db:
        db.execute("INSERT INTO outbox(id,to_,subject,body,created) VALUES(?,?,?,?,?)", (key, to, " ".join(subject.split())[:150], body, stamp()))
    return key


def _take(store):
    """The mails whose time has come. Taking them moves their next try ahead: 1, 5, 25 minutes, 2 hours, 10 hours. So no other process sends them too."""
    with store.tx() as db:
        rows = db.execute("SELECT * FROM outbox WHERE sent IS NULL AND tries<5 AND next<=? ORDER BY created LIMIT 200", (stamp(),)).fetchall()
        for row in rows:
            db.execute("UPDATE outbox SET tries=tries+1, next=? WHERE id=?", (later(minutes=5 ** row["tries"]), row["id"]))
    return rows


@contextlib.contextmanager
def _line(config):
    """A line to the mail server that lets us in. Port 465 is encrypted from the first byte, every other port after STARTTLS."""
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
    """Send what is waiting. The text is deleted once it is sent. The log says when it fails, but never to whom."""
    rows, done = _take(store) if config.smtp_host else [], 0
    if not rows:
        return 0
    try:
        with _line(config) as line:
            for row in rows:
                try:
                    line.send_message(_letter(row, config))
                    result, done = (stamp(), None, "", row["id"]), done + 1
                except smtplib.SMTPRecipientsRefused:
                    result = (None, "refused", row["body"], row["id"])
                except smtplib.SMTPResponseException as problem:  # The server refuses this one. The others can still go.
                    result = (None, f"{type(problem).__name__} {problem.smtp_code}", row["body"], row["id"])
                if result[1]:
                    print(f"One mail was not taken: {result[1]}", file=sys.stderr, flush=True)
                with store.tx() as db:
                    db.execute("UPDATE outbox SET sent=?, error=?, body=? WHERE id=?", result)
    except (OSError, smtplib.SMTPException) as problem:
        print(f"The mail server cannot be used: {type(problem).__name__}. See: securifu check", file=sys.stderr, flush=True)
        with store.tx() as db:
            for row in rows:
                db.execute("UPDATE outbox SET error=? WHERE id=? AND sent IS NULL", (type(problem).__name__, row["id"]))
    return done
