"""Settings from the environment. Secrets are read here and shown nowhere."""

import dataclasses
import os
import pathlib
import re
from urllib.parse import urlsplit

PACKAGE = pathlib.Path(__file__).resolve().parent


def folder(name):
    """`company` or `web`: next to the package in the repository, inside the package once it is installed."""
    inside = PACKAGE / f"_{name}"
    return inside if inside.is_dir() else PACKAGE.parent / name


def home():
    return pathlib.Path(os.environ.get("XDG_DATA_HOME") or pathlib.Path.home() / ".local" / "share") / "securifu"


@dataclasses.dataclass(frozen=True)
class Config:
    mode: str = "local"  # local: links are shown on the page, keys are trial keys. live: the real thing.
    site: str = "http://localhost:8140"
    data: pathlib.Path = dataclasses.field(default_factory=home)
    company: pathlib.Path = dataclasses.field(default_factory=lambda: folder("company"))
    owners: tuple = ()  # email addresses that may go backstage
    proxies: int = 0  # how many proxies in front of us write X-Forwarded-For
    smtp_host: str = ""
    smtp_port: int = 465
    smtp_user: str = ""
    smtp_password: str = dataclasses.field(default="", repr=False)
    mail_from: str = ""
    mail_door: str = ""  # where the machine that runs us takes mails without a password, instead of a mail server
    stripe_key: str = dataclasses.field(default="", repr=False)
    stripe_hook: str = dataclasses.field(default="", repr=False)
    stripe_tax: bool = False  # Stripe Tax adds VAT. Switch it on in the Stripe dashboard first.
    stripe_managed: bool = False  # Stripe is the seller (Managed Payments). It has to accept the account first.
    prices: dict = dataclasses.field(default_factory=dict)  # plan id → Stripe price id
    doors: dict = dataclasses.field(default_factory=dict, repr=False)  # google and linkedin → (client id, client secret)
    author: bool = False  # let the author model draft lessons and answer questions
    study: int = 2  # how many teachers may write a deeper draft in one daily round, when the author model is on
    answers: int = 300  # how many questions the author model answers in one day, for the whole house. After that, the lessons answer.
    private: bool = False  # an installation for one organisation: no public sign-up
    upstream: str = ""  # another academy whose new lessons are offered here, for example https://securi.foo
    upstream_key: str = ""  # the fingerprint of the keys of its prompt book
    upstream_take: bool = False  # take its signed editions over without asking, as the offline edition does
    vault: str = ""  # where the running copy goes, for a machine that loses its disk. See vault.py
    vault_key: str = dataclasses.field(default="", repr=False)
    vault_known: bool = False  # this house was open before, so there has to be a running copy

    @property
    def live(self):
        return self.mode == "live"

    @property
    def mails(self):
        """Whether there is a way out for mails."""
        return bool(self.smtp_host or self.mail_door)

    @property
    def host(self):
        return urlsplit(self.site).netloc

    @property
    def did(self):
        return "did:web:" + self.host.replace(":", "%3A")

    @classmethod
    def read(cls, env=os.environ):
        def get(name, default=""):
            path = env.get(f"SECURIFU_{name}_FILE")
            return pathlib.Path(path).read_text("utf-8").strip() if path else env.get(f"SECURIFU_{name}", default).strip()
        mode = get("MODE", "local")
        if mode not in ("local", "live"):
            raise SystemExit("SECURIFU_MODE is local or live.")
        site = get("SITE", "https://securi.foo" if mode == "live" else "http://localhost:8140").rstrip("/")
        parts = urlsplit(site)
        if not parts.netloc or parts.path or parts.scheme not in ("http", "https") or (mode == "live" and parts.scheme != "https"):
            raise SystemExit("SECURIFU_SITE is the address of the site without a path. A live site needs https.")
        upstream, key = get("UPSTREAM").rstrip("/"), get("UPSTREAM_KEY")
        if upstream and not re.fullmatch(r"https://[^/\s]+|http://localhost:\d+", upstream):
            raise SystemExit("SECURIFU_UPSTREAM is the address of the academy that this house follows, for example https://securi.foo")
        if upstream and not re.fullmatch(r"sha256:[0-9a-f]{64}", key):
            raise SystemExit("SECURIFU_UPSTREAM_KEY has to hold the fingerprint of the keys behind that prompt book. This command shows it: securifu book verify --site-keys")
        return cls(
            mode=mode, site=site, data=pathlib.Path(get("DATA", str(home()))), company=pathlib.Path(get("COMPANY", str(folder("company")))),
            owners=tuple(sorted({item.lower() for item in re.split(r"[,\s]+", get("OWNERS")) if "@" in item})), proxies=int(get("PROXIES", "0")),
            smtp_host=get("SMTP_HOST"), smtp_port=int(get("SMTP_PORT", "465")), smtp_user=get("SMTP_USER"), smtp_password=get("SMTP_PASSWORD"), mail_from=get("MAIL_FROM"), mail_door=get("MAIL_DOOR"),
            stripe_key=get("STRIPE_KEY"), stripe_hook=get("STRIPE_HOOK"), stripe_tax=get("STRIPE_TAX", "off") == "on", stripe_managed=get("STRIPE_MANAGED", "off") == "on",
            prices={plan: get(f"PRICE_{plan.upper()}") for plan in ("individual", "individual_year", "business", "staff") if get(f"PRICE_{plan.upper()}")},
            doors={name: (get(f"{name.upper()}_ID"), get(f"{name.upper()}_SECRET")) for name in ("google", "linkedin") if get(f"{name.upper()}_ID") and get(f"{name.upper()}_SECRET")},
            author=get("AUTHOR", "off") == "on", study=int(get("STUDY", "2")), answers=int(get("ANSWERS", "300")), private=get("PRIVATE", "no") == "yes", upstream=upstream, upstream_key=key,
            upstream_take=get("UPSTREAM_TAKE", "no") == "yes", vault=get("VAULT"), vault_key=get("VAULT_KEY"), vault_known=get("VAULT_KNOWN", "no") == "yes")
