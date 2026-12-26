#!/usr/bin/env python3
"""Is Cloudflare set up as the house needs it? This only reads. It changes nothing.

  python3 deploy/cloudflare/check.py             looks at the site from outside
  CLOUDFLARE_API_TOKEN=… python3 …/check.py      looks into the account as well

Make the token under My Profile, API Tokens, Create Custom Token, with these rights to read:
Zone: Zone, DNS, Zone Settings, Transform Rules, Bot Management, Email Sending.
Account: Account Settings, Cloudflare Pages, Workers Scripts, Workers R2 Storage.
"""

import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

API, HERE = "https://api.cloudflare.com/client/v4", pathlib.Path(__file__).resolve().parent
SETTINGS = {  # setting → the values that are fine, and why
    "ssl": (("full", "strict"), "SSL/TLS has to be Full (strict)."),
    "always_use_https": (("on",), "Always Use HTTPS has to be on."),
    "min_tls_version": (("1.2", "1.3"), "The minimum TLS version has to be 1.2."),
    "rocket_loader": (("off",), "Rocket Loader has to be off. It rewrites our scripts, and our pages refuse that."),
    "email_obfuscation": (("off",), "Email Address Obfuscation has to be off. It puts a script into our pages, and they refuse it."),
    "browser_check": (("off",), "Browser Integrity Check has to be off. It turns away programs, and at /mcp and /a2a programs are our guests."),
    "browser_cache_ttl": ((0,), "Browser Cache TTL has to be Respect Existing Headers. Our answers say themselves how long they may be kept."),
    "development_mode": (("off", 0), "Development Mode is on, so nothing is kept at the edge."),
}


GUARDS = {"content-security-policy", "permissions-policy", "strict-transport-security", "referrer-policy", "x-frame-options", "x-content-type-options", "cross-origin-opener-policy"}  # The headers that protect our pages.


class NoAnswer(Exception):
    pass


def settings(name):
    """The configuration files next to this one."""
    return json.loads(re.sub(r"(?m)(^|\s)//.*$", "", (HERE / name / "wrangler.jsonc").read_text("utf-8")))


class Account:
    def __init__(self, token):
        self.token = token

    def __call__(self, path, **headers):
        """The answer of the API, None when there is no such thing."""
        request = urllib.request.Request(API + path, headers={"Authorization": f"Bearer {self.token}", "Accept": "application/json", **headers})
        try:
            with urllib.request.urlopen(request, timeout=30) as answer:
                return json.loads(answer.read())["result"]
        except urllib.error.HTTPError as problem:
            if problem.code == 404:
                return None
            raise NoAnswer("the token has no right to read this" if problem.code in (401, 403) else f"Cloudflare answered {problem.code}") from None
        except (OSError, ValueError) as problem:
            raise NoAnswer(str(problem)) from None


class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def visit(url, body=None):
    """One visit without following anything. Returns status, headers and text."""
    request = urllib.request.Request(url, body, {"User-Agent": "securifu-check/1", "Accept": "application/json, text/event-stream, text/html", **({"Content-Type": "application/json"} if body else {})})
    try:
        answer = urllib.request.build_opener(Stay).open(request, timeout=30)
    except urllib.error.HTTPError as problem:
        answer = problem
    except OSError as problem:
        raise NoAnswer(str(getattr(problem, "reason", problem))) from None
    return answer.status, answer.headers, answer.read(3_000_000).decode("utf-8", "replace")


def inside(ask, door, house):
    """What the account says. Yields (level, sentence)."""
    host, project, worker, bucket = door["vars"]["HOST"], door["name"], house["name"], house["r2_buckets"][0]

    def look(what, work):
        """One part of the check. When it cannot be read, the others go on."""
        try:
            yield from work()
        except NoAnswer as problem:
            yield "look", f"{what} could not be checked: {problem}."

    zones = ask(f"/zones?name={host}")
    if not zones:
        yield "stop", f"{host} is not in this account. Add it in the dashboard with the free plan. Cloudflare then names two name servers for it."
        return
    zone = zones[0]
    account, zone_path = zone["account"]["id"], f"/zones/{zone['id']}"
    live = zone["status"] == "active"
    if live:
        yield "ok", f"{host} is active at Cloudflare."
    else:
        yield "stop", f"{host} still answers somewhere else. Enter these name servers where you bought the domain, and switch DNSSEC off there first: {', '.join(zone['name_servers'])}."
    if zone.get("paused"):
        yield "stop", f"Cloudflare is paused for {host}."

    def records():
        found, target = ask(f"{zone_path}/dns_records?per_page=500"), f"{project}.pages.dev"
        for name in (host, f"www.{host}"):
            mine = [row for row in found if row["name"] == name and row["type"] in ("A", "AAAA", "CNAME")]
            wrong = [f"{row['type']} {row['content']}" for row in mine if row["content"].rstrip(".") != target]
            if wrong:
                yield "stop", f"{name} still leads to the old site: {', '.join(wrong)}. Delete these records and connect {name} in the Pages project under Custom domains."
            elif not mine:
                yield "stop", f"{name} leads nowhere. Connect it in the Pages project under Custom domains."
            elif not all(row.get("proxied") for row in mine):
                yield "stop", f"The record of {name} is not proxied, so nothing at Cloudflare protects or keeps the pages."
            else:
                yield "ok", f"{name} leads to the Pages project."
        policy = next((row["content"].replace(" ", "") for row in found if row["type"] == "TXT" and row["name"] == f"_dmarc.{host}"), "")
        mailbox = sorted({row["content"].rstrip(".") for row in found if row["type"] == "MX" and row["name"] == host and not row["content"].rstrip(".").endswith(".mx.cloudflare.net")})
        if not policy:
            yield "look", f"There is no DMARC record for {host}. Many mail servers want one before they take our sign-in links."
        elif mailbox and "p=reject" in policy:
            yield "look", f"Your mailbox is at {mailbox[0]}, and the DMARC record tells the world to reject whatever it cannot check. Send a mail from there to somebody outside. If it does not arrive, change the record to p=none."

    def pages():
        base = f"/accounts/{account}/pages/projects/{project}"
        found = ask(base)
        if not found:
            yield "stop", f"There is no Pages project {project}. See docs/cloudflare.md, step 4."
            return
        production = found["deployment_configs"]["production"]
        stage = (found.get("canonical_deployment") or {}).get("latest_stage") or {}
        if stage.get("status") != "success":
            yield "stop", f"The Pages project {project} has no finished deployment."
        if (production.get("services") or {}).get("HOUSE", {}).get("service") != worker:
            yield "stop", f"The door does not know the house. The Pages project needs a service binding HOUSE to the Worker {worker}."
        states = {row["name"]: row["status"] for row in ask(f"{base}/domains") or []}
        for name in (host, f"www.{host}"):
            if states.get(name) != "active":
                yield "stop", f"{name} is {'not connected to' if name not in states else states[name] + ' in'} the Pages project."
        trial = (production.get("env_vars") or {}).get("TRIAL", {}).get("value")
        if states.get(host) == "active" and trial == "yes":
            yield "look", "TRIAL is still yes, so there is a second address with the whole site. Change it to no in deploy/cloudflare/pages/wrangler.jsonc and deploy once more."
        if states.get(host) == "active" and stage.get("status") == "success":
            yield "ok", f"The Pages project {project} serves {host}."

    def script():
        base = f"/accounts/{account}/workers/scripts/{worker}"
        secrets = ask(f"{base}/secrets")
        if secrets is None:
            yield "stop", f"There is no Worker {worker}. See docs/cloudflare.md, step 3."
            return
        names = {row["name"] for row in secrets}
        if "SECURIFU_VAULT_KEY" not in names:
            yield "stop", "The Worker has no secret SECURIFU_VAULT_KEY, so the house does not open."
        for name, what in (("SECURIFU_STRIPE_KEY", "take payments"), ("SECURIFU_STRIPE_HOOK", "hear from Stripe"), ("SECURIFU_GOOGLE_SECRET", "offer the sign-in with Google"), ("SECURIFU_LINKEDIN_SECRET", "offer the sign-in with LinkedIn")):
            if name not in names:
                yield "look", f"The house cannot {what} yet: {name} is not set."
        if (ask(f"{base}/subdomain") or {}).get("enabled"):
            yield "stop", f"The Worker {worker} also answers at workers.dev. Switch that off, so that nobody comes in past the door."
        if not (ask(f"{base}/schedules") or {}).get("schedules"):
            yield "stop", f"The Worker {worker} has no timer. Without it the daily round waits for a visitor."
        yield "ok", f"The Worker {worker} is there."

    def store():
        base = f"/accounts/{account}/r2/buckets/{bucket['bucket_name']}"
        where = {"cf-r2-jurisdiction": bucket["jurisdiction"]}
        if ask(base, **where) is None:
            yield "stop", f"There is no R2 bucket {bucket['bucket_name']} in the EU. See docs/cloudflare.md, step 2."
        elif (ask(f"{base}/domains/managed", **where) or {}).get("enabled"):
            yield "stop", f"The R2 bucket {bucket['bucket_name']} is open to everybody. Switch its public address off."
        else:
            yield "ok", f"The R2 bucket {bucket['bucket_name']} is there, in the EU and closed."

    def mail():
        found = [row for row in ask(f"{zone_path}/email/sending/subdomains") or [] if row.get("name") == host and row.get("enabled", True)]
        if any(row.get("preview_enabled") for row in found):
            yield "look", f"Cloudflare keeps the mails of {host} readable in its log, with their sign-in links. Switch the preview off in the settings of the domain under Email Sending."
        if found:
            yield "ok", f"Cloudflare sends mail for {host}."
        else:
            yield "stop", f"Cloudflare does not send mail for {host} yet, so nobody gets a sign-in link. Dashboard: Compute, Email Service, Email Sending, Onboard Domain."

    def rules():
        wrong = 0
        for name, (fine, why) in SETTINGS.items():
            found = ask(f"{zone_path}/settings/{name}")
            if found and found["value"] not in fine:
                wrong += 1
                yield "stop", why
        for rule in (ask(f"{zone_path}/rulesets/phases/http_response_headers_transform/entrypoint") or {}).get("rules", []):
            over = sorted(name for name in (rule.get("action_parameters") or {}).get("headers", {}) if name.lower() in GUARDS)
            if over and rule.get("enabled", True):
                wrong += 1
                yield "stop", f"A rule from before overwrites {', '.join(over)}, and that header protects our pages. Switch the rule off: Rules, Transform Rules, Modify Response Header."
        if (ask(f"{zone_path}/settings/rum") or {}).get("value") == "on":  # The switch of the site in the list of Web Analytics is not enough. This one counts.
            wrong += 1
            yield "stop", "Web Analytics puts a script into our pages, and they refuse it. Switch it off for the whole domain: Analytics & Logs, Web Analytics, Manage site, Disable."
        if (ask(f"{zone_path}/settings/security_level") or {}).get("value") == "under_attack":
            wrong += 1
            yield "stop", "Under Attack mode is on. It asks every visitor for a sign of life, and no agent can give one."
        if not wrong:
            yield "ok", "The settings of the domain fit."

    def bots():
        found, wrong = ask(f"{zone_path}/bot_management") or {}, []
        wrong += ["Bot Fight Mode"] if found.get("fight_mode") else []
        wrong += [f"the block on AI {word}" for key, word in (("ai_user", "assistants"), ("ai_search", "search")) if found.get(key) == "block"]
        wrong += [f"the block on {name.replace('_', ' ')}" for name, value in (found.get("ai_agents") or {}).items() if value == "block"]
        wrong += ["the block on AI bots"] if found.get("ai_bots_protection") == "block" and "ai_user" not in found else []
        wrong += ["AI Labyrinth"] if found.get("crawler_protection") == "enabled" else []
        if wrong:
            yield "stop", f"Switch off {', '.join(wrong)}. Claude, ChatGPT and the agents of our customers are guests here."
        if found.get("enable_js"):
            yield "stop", "Switch off JavaScript Detections. They put a script into our pages, and they refuse it."
        if not wrong and not found.get("enable_js"):
            yield "ok", "Agents and assistants may come in."

    for what, work in (("The DNS records", records), ("The Pages project", pages), ("The Worker", script), ("The R2 bucket", store), ("The mails", mail), ("The settings of the domain", rules), ("The rules for bots", bots)):
        yield from look(what, work)


def outside(go, door):
    """What a visitor and an agent see. Yields (level, sentence)."""
    host = door["vars"]["HOST"]
    try:
        servers = sorted(row["data"].rstrip(".") for row in json.loads(go(f"https://dns.google/resolve?name={host}&type=NS")[2]).get("Answer", []))
        ours = bool(servers) and all(name.endswith(".ns.cloudflare.com") for name in servers)
        yield ("ok", f"{host} uses the name servers of Cloudflare.") if ours else ("stop", f"{host} does not use the name servers of Cloudflare yet, but {', '.join(servers) or 'none at all'}.")
    except (NoAnswer, ValueError, KeyError) as problem:
        yield "look", f"The name servers of {host} could not be read: {problem}."
    try:
        status, headers, text = go(f"https://{host}/")
    except NoAnswer as problem:
        yield "stop", f"https://{host}/ does not answer: {problem}."
        return
    if 520 <= status <= 530:
        yield "stop", f"Cloudflare answers for {host}, and the server behind it does not work (error {status}). So visitors see no site at all."
        return
    if status != 200 or "Securi Fu" not in text:
        yield "stop", f"https://{host}/ answers {status}, and not with our site."
        return
    yield "ok", f"https://{host}/ shows our site."
    if "script-src 'self'" not in headers.get("Content-Security-Policy", "") or not headers.get("Strict-Transport-Security"):
        yield "stop", "The headers that protect our pages do not arrive."
    if re.search(r"cloudflareinsights|/cdn-cgi/|rocket-loader", text):
        yield "stop", "Something at Cloudflare puts a script into our pages. Switch off Web Analytics for this site, Rocket Loader and Email Address Obfuscation."
    for url, target in ((f"http://{host}/plans", f"https://{host}/plans"), (f"https://www.{host}/plans", f"https://{host}/plans")):
        try:
            status, headers, _ = go(url)
            fits = status in (301, 302, 307, 308) and headers.get("Location") == target
        except NoAnswer as problem:
            status, fits = problem, False
        yield ("ok", f"{url} leads to {target}.") if fits else ("stop", f"{url} does not lead to {target}: {status}.")
    question = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}).encode()
    try:
        status, _, text = go(f"https://{host}/mcp", question)
    except NoAnswer as problem:
        status, text = problem, ""
    yield ("ok", "An agent gets in at /mcp and sees the tools.") if status == 200 and "talk_to_teacher" in text else ("stop", f"An agent does not get in at /mcp: {status}. The rules for bots at Cloudflare are the usual reason.")
    try:
        status, _, text = go(f"https://{host}/.well-known/did.json")
        right = status == 200 and json.loads(text)["id"] == f"did:web:{host}"
    except (NoAnswer, ValueError, KeyError):
        right = False
    yield ("ok", "Everybody can read the public keys.") if right else ("stop", "The public keys at /.well-known/did.json are missing, so nobody can check a certificate.")


def main():
    door, house, token = settings("pages"), settings("house"), os.environ.get("CLOUDFLARE_API_TOKEN", "")
    found = []
    if token:
        try:
            found += inside(Account(token), door, house)
        except NoAnswer as problem:
            found.append(("stop", f"The account cannot be read: {problem}."))
    else:
        print("Without CLOUDFLARE_API_TOKEN this looks only from outside.\n")
    found += outside(visit, door)
    for level in ("stop", "look", "ok"):
        for text in (text for name, text in found if name == level):
            print(f"[{level}] {text}")
    return int(any(level == "stop" for level, _ in found))


if __name__ == "__main__":
    sys.exit(main())
