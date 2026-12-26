"""The files in deploy/cloudflare: they fit together, they fit the house, and the check finds what is wrong with an account."""

import copy
import importlib.util
import json
import pathlib
import re
import tempfile
import unittest

from securifu import files
from securifu.vault import Vault
from .test_vault import KEY, Shelf

ROOT = pathlib.Path(__file__).resolve().parent.parent


class AtCloudflare(unittest.TestCase):
    """What the files in deploy/cloudflare say has to fit together, and with the house."""

    @staticmethod
    def settings(name):
        text = (ROOT / "deploy" / "cloudflare" / name / "wrangler.jsonc").read_text("utf-8")
        return json.loads(re.sub(r"(?m)(^|\s)//.*$", "", text))

    def test_the_door_and_the_house_know_each_other(self):
        door, house = self.settings("pages"), self.settings("house")
        self.assertEqual(door["services"], [{"binding": "HOUSE", "service": house["name"]}])
        self.assertEqual("https://" + door["vars"]["HOST"], house["vars"]["SECURIFU_SITE"])
        self.assertIn(house["send_email"][0]["allowed_sender_addresses"][0], house["vars"]["SECURIFU_MAIL_FROM"])
        self.assertEqual({house["vars"]["JURISDICTION"], house["r2_buckets"][0]["jurisdiction"], *house["containers"][0]["images"]["house"]["jurisdictions"]}, {"eu"})
        self.assertFalse(house["workers_dev"] or house["preview_urls"])
        self.assertTrue(house["keep_vars"])  # Otherwise the first build forgets who the owner is.
        image = house["containers"][0]["images"]["house"]
        self.assertTrue((ROOT / "deploy" / "cloudflare" / "house" / image["dockerfile"]).is_file())
        self.assertEqual((ROOT / "deploy" / "cloudflare" / "house" / image["build_context"]).resolve(), ROOT)

    def test_the_worker_takes_every_name_of_the_running_copy(self):
        text = (ROOT / "deploy" / "cloudflare" / "house" / "index.js").read_text("utf-8")
        names = re.compile(re.search(r"const NAMES = /(.+)/;", text)[1].replace("\\/", "/"))
        shelf = Shelf()
        vault = Vault(shelf, KEY)
        for name in (vault._name(b"x"), "last", "days/2026-12-26"):
            self.assertTrue(names.fullmatch(name), name)
        for name in ("pages/house/", "blocks/../last", "last2", ""):
            self.assertFalse(names.fullmatch(name), name)

    def test_the_files_for_pages(self):
        with tempfile.TemporaryDirectory() as folder:
            target = pathlib.Path(folder)
            count = files.pages(target)
            door = (target / "_worker.js").read_text("utf-8")
            known = json.loads(re.search(r"^const FILES = (.+);", door, re.M)[1])
            self.assertEqual((count, len(known)), (len(files.everything()), count))
            for path, (content, kind, version) in files.everything().items():
                self.assertEqual(((target / path[1:]).read_bytes(), known[path][:2]), (content, [version, kind]), path)
            self.assertIn('"Strict-Transport-Security"', door)
            self.assertLess(max(path.stat().st_size for path in target.rglob("*") if path.is_file()), 25 << 20)  # The limits of Pages.
            self.assertLess(count, 20_000)


class Checked(unittest.TestCase):
    """The check, with a stand-in for the account. The answers have the form of the API reference of December 2026."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("cloudflare_check", ROOT / "deploy" / "cloudflare" / "check.py")
        cls.check = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.check)
        cls.door, cls.house = cls.check.settings("pages"), cls.check.settings("house")

    def setUp(self):
        zone, project, worker, bucket = "/zones/z1", "/accounts/a1/pages/projects/securi-fu", "/accounts/a1/workers/scripts/securi-fu-house", "/accounts/a1/r2/buckets/securi-fu"
        self.zone, self.project, self.worker, self.bucket = zone, project, worker, bucket
        self.account = {
            "/zones?name=securi.foo": [{"id": "z1", "status": "active", "paused": False, "name_servers": ["ada.ns.cloudflare.com", "bob.ns.cloudflare.com"], "account": {"id": "a1"}}],
            f"{zone}/dns_records?per_page=500": [*({"type": "CNAME", "name": name, "content": "securi-fu.pages.dev", "proxied": True} for name in ("securi.foo", "www.securi.foo")),
                                                 {"type": "TXT", "name": "_dmarc.securi.foo", "content": "v=DMARC1; p=reject;"}],
            project: {"deployment_configs": {"production": {"services": {"HOUSE": {"service": "securi-fu-house"}}, "env_vars": {"TRIAL": {"type": "plain_text", "value": "no"}}}}, "canonical_deployment": {"latest_stage": {"status": "success"}}},
            f"{project}/domains": [{"name": "securi.foo", "status": "active"}, {"name": "www.securi.foo", "status": "active"}],
            f"{worker}/secrets": [{"name": name} for name in ("SECURIFU_VAULT_KEY", "SECURIFU_STRIPE_KEY", "SECURIFU_STRIPE_HOOK", "SECURIFU_GOOGLE_SECRET", "SECURIFU_LINKEDIN_SECRET")],
            f"{worker}/subdomain": {"enabled": False}, f"{worker}/schedules": {"schedules": [{"cron": "*/5 * * * *"}]},
            bucket: {"name": "securi-fu"}, f"{bucket}/domains/managed": {"enabled": False},
            f"{zone}/email/sending/subdomains": [{"name": "securi.foo", "enabled": True}],
            **{f"{zone}/settings/{name}": {"id": name, "value": fine[0]} for name, (fine, _) in self.check.SETTINGS.items()},
            f"{zone}/rulesets/phases/http_response_headers_transform/entrypoint": {"rules": [{"enabled": True, "action_parameters": {"headers": {"X-Shop": {"operation": "set", "value": "1"}}}}, {"enabled": False, "action_parameters": {"headers": {"Content-Security-Policy": {"operation": "set", "value": "default-src *"}}}}]},
            "/accounts/a1/rum/site_info/list?per_page=100": [{"auto_install": False, "ruleset": {"zone_name": "securi.foo"}}, {"auto_install": True, "ruleset": {"zone_name": "example.com"}}],
            f"{zone}/bot_management": {"fight_mode": False, "enable_js": False, "ai_user": "disabled", "ai_search": "disabled", "ai_training": "block", "crawler_protection": "disabled", "ai_agents": {"anthropic_agent": "disabled"}},
        }

    def look(self, account=None):
        def ask(path, **headers):
            if "/r2/" in path:
                self.assertEqual(headers, {"cf-r2-jurisdiction": "eu"})
            found = (account or self.account).get(path)
            if isinstance(found, Exception):
                raise found
            return found
        return list(self.check.inside(ask, self.door, self.house))

    def with_(self, path, change):
        account = copy.deepcopy(self.account)
        account[path] = change(account[path]) if callable(change) else change
        return [text for level, text in self.look(account) if level != "ok"]

    def test_a_good_account(self):
        self.assertEqual({level for level, _ in self.look()}, {"ok"})
        self.assertEqual(len(self.look()), 9)

    def test_what_can_be_wrong(self):
        zone, project, worker, bucket = self.zone, self.project, self.worker, self.bucket
        for path, change, words in (
                ("/zones?name=securi.foo", [], "is not in this account"),
                ("/zones?name=securi.foo", lambda found: [{**found[0], "status": "pending"}], "ada.ns.cloudflare.com, bob.ns.cloudflare.com"),
                (f"{zone}/dns_records?per_page=500", lambda found: [{"type": "A", "name": "securi.foo", "content": "198.185.159.144", "proxied": False}, *found[1:]], "still leads to the old site: A 198.185.159.144"),
                (f"{zone}/dns_records?per_page=500", lambda found: found[1:], "securi.foo leads nowhere"),
                (f"{zone}/dns_records?per_page=500", lambda found: found[:2], "no DMARC record"),
                (f"{zone}/dns_records?per_page=500", lambda found: [*found, {"type": "MX", "name": "securi.foo", "content": "mx1.mail.example"}], "Your mailbox is at mx1.mail.example"),
                (project, None, "There is no Pages project"),
                (project, lambda found: {**found, "deployment_configs": {"production": {"env_vars": {"TRIAL": {"value": "yes"}}}}}, "The door does not know the house"),
                (project, lambda found: {**found, "canonical_deployment": None}, "no finished deployment"),
                (f"{project}/domains", lambda found: [{"name": "securi.foo", "status": "pending"}], "securi.foo is pending in the Pages project"),
                (f"{worker}/secrets", None, "There is no Worker"),
                (f"{worker}/secrets", lambda found: found[1:], "no secret SECURIFU_VAULT_KEY"),
                (f"{worker}/secrets", lambda found: found[:1], "SECURIFU_STRIPE_KEY is not set"),
                (f"{worker}/subdomain", {"enabled": True}, "workers.dev"),
                (f"{worker}/schedules", {"schedules": []}, "has no timer"),
                (bucket, None, "There is no R2 bucket"),
                (f"{bucket}/domains/managed", {"enabled": True}, "open to everybody"),
                (f"{zone}/email/sending/subdomains", [], "does not send mail"),
                (f"{zone}/email/sending/subdomains", lambda found: [{**found[0], "preview_enabled": True}], "readable in its log"),
                (f"{zone}/settings/ssl", {"value": "flexible"}, "Full (strict)"),
                (f"{zone}/settings/browser_check", {"value": "on"}, "programs are our guests"),
                (f"{zone}/settings/security_level", {"value": "under_attack"}, "Under Attack"),
                (f"{zone}/settings/browser_cache_ttl", {"value": 14400}, "Respect Existing Headers"),
                (f"{zone}/rulesets/phases/http_response_headers_transform/entrypoint", lambda found: {"rules": [{**found["rules"][1], "enabled": True}]}, "overwrites Content-Security-Policy"),
                ("/accounts/a1/rum/site_info/list?per_page=100", lambda found: [{**found[0], "auto_install": True}], "Web Analytics puts a script"),
                (f"{zone}/bot_management", lambda found: {**found, "fight_mode": True, "ai_user": "block", "ai_agents": {"anthropic_agent": "block", "openai_agent": "disabled"}}, "Switch off Bot Fight Mode, the block on AI assistants, the block on anthropic agent."),
                (f"{zone}/bot_management", lambda found: {**found, "enable_js": True}, "JavaScript Detections"),
                (f"{zone}/bot_management", self.check.NoAnswer("the token has no right to read this"), "The rules for bots could not be checked: the token has no right to read this.")):
            found = self.with_(path, change)
            self.assertIn(words, " ".join(found), path)
            self.assertLessEqual(len(found), 5, found)

    def test_from_outside(self):
        head = {"Content-Security-Policy": "script-src 'self'", "Strict-Transport-Security": "max-age=1"}
        names = "https://dns.google/resolve?name=securi.foo&type=NS"
        site = {names: (200, {}, '{"Answer": [{"data": "ada.ns.cloudflare.com."}, {"data": "bob.ns.cloudflare.com."}]}'), "https://securi.foo/": (200, head, "Securi Fu"), "http://securi.foo/plans": (301, {"Location": "https://securi.foo/plans"}, ""), "https://www.securi.foo/plans": (301, {"Location": "https://securi.foo/plans"}, ""),
                "https://securi.foo/mcp": (200, {}, '{"result": {"tools": [{"name": "talk_to_teacher"}]}}'), "https://securi.foo/.well-known/did.json": (200, {}, '{"id": "did:web:securi.foo"}')}

        def look(**change):
            found = {**site, **{key.replace("_", "/"): value for key, value in change.items()}}
            return [text for level, text in self.check.outside(lambda url, body=None: found[url], self.door) if level != "ok"]
        self.assertEqual(look(), [])
        for url, answer, words in (("https://securi.foo/", (200, head, 'Securi Fu <script src="https://static.cloudflareinsights.com/beacon.min.js">'), "puts a script into our pages"), ("https://securi.foo/", (200, {}, "Securi Fu"), "headers"),
                                   ("https://securi.foo/", (200, head, "Coming soon"), "not with our site"), ("https://securi.foo/", (525, {}, "error code: 525"), "does not work (error 525)"),
                                   (names, (200, {}, '{"Answer": [{"data": "ns1.squarespacedns.com."}]}'), "but ns1.squarespacedns.com"), (names, (403, {}, "no"), "could not be read"), ("https://www.securi.foo/plans", (200, {}, ""), "does not lead to"),
                                   ("https://securi.foo/mcp", (403, {}, "Just a moment"), "rules for bots"), ("https://securi.foo/.well-known/did.json", (200, {}, '{"id": "did:web:other"}'), "public keys")):
            before, site[url] = site[url], answer
            self.assertIn(words, " ".join(look()), url)
            site[url] = before


if __name__ == "__main__":
    unittest.main()
