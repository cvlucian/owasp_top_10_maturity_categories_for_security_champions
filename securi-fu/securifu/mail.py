"""Outgoing mail: written to the outbox first and sent by the daily round or right away."""

import email.message
import email.utils
import smtplib
import ssl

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


def send(store, config):
    """Send what is waiting. The text is deleted once it is sent."""
    rows = _take(store) if config.smtp_host else []
    if not rows:
        return 0
    done, context = 0, ssl.create_default_context()
    try:
        if config.smtp_port == 465:
            line = smtplib.SMTP_SSL(config.smtp_host, config.smtp_port, timeout=20, context=context)
        else:
            line = smtplib.SMTP(config.smtp_host, config.smtp_port, timeout=20)
            line.starttls(context=context)
        with line:
            if config.smtp_user:
                line.login(config.smtp_user, config.smtp_password)
            for row in rows:
                message = email.message.EmailMessage()
                message["From"], message["To"], message["Subject"] = config.mail_from, row["to_"], row["subject"]
                message["Date"], message["Message-ID"] = email.utils.localtime(), email.utils.make_msgid(domain=config.host.split(":")[0])
                message["Auto-Submitted"] = "auto-generated"
                message.set_content(row["body"] + f"\n\nSecuri Fu · {config.site}\n")
                try:
                    line.send_message(message)
                    result, done = (stamp(), None, "", row["id"]), done + 1
                except smtplib.SMTPRecipientsRefused:
                    result = (None, "refused", row["body"], row["id"])
                with store.tx() as db:
                    db.execute("UPDATE outbox SET sent=?, error=?, body=? WHERE id=?", result)
    except (OSError, smtplib.SMTPException) as problem:
        with store.tx() as db:
            for row in rows:
                db.execute("UPDATE outbox SET error=? WHERE id=? AND sent IS NULL", (type(problem).__name__, row["id"]))
    return done
