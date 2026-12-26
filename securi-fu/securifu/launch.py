"""What is still missing before the academy may open to the public.

"stop" items have to be solved. "look" items are for a person to weigh.
"""

import datetime
import importlib.resources
import importlib.util
import json
import os
import re
import shutil
import stat

from .billing import compare, wallets
from .canon import digest
from .company import Company
from .doors import SERVICES
from .mail import knock
from .store import later, now


def _problems(company, growth):
    """What is wrong with the teachers' files. Every scene is played for this, which takes seconds on a small machine, so the answer is kept until a file or the rules change."""
    if not growth:
        return company.check()
    rules = [importlib.resources.files(__package__).joinpath(name).read_bytes() for name in ("company.py", "stage.py")]
    state = digest([[path.name, digest(path.read_bytes())] for path in sorted(company.home.rglob("*.json"))] + [digest(text) for text in rules])
    kept = json.loads(growth.store.meta("files") or "{}")
    if kept.get("state") != state:
        kept = {"state": state, "problems": company.check()}
        growth.store.meta("files", json.dumps(kept, ensure_ascii=False))
    return kept["problems"]


def check(config, growth=None, prices=compare, post=knock, pays=wallets):
    """`growth` belongs to the running academy. With it, the check also sees how the daily rounds go."""
    found = []

    def stop(bad, text):
        if bad:
            found.append(("stop", text))

    def look(bad, text):
        if bad:
            found.append(("look", text))
    company = Company(config.company)
    seller, plans = company.plans["seller"], company.plans
    stop(not config.live, "SECURIFU_MODE is local. A public site needs SECURIFU_MODE=live.")
    stop(not config.site.startswith("https://"), "SECURIFU_SITE has to be an https address.")
    look(company.house["site"] != config.host, f"The house calls itself {company.house['site']} and SECURIFU_SITE says {config.host}.")
    keys = config.data / "keys" / "keys.json"
    if not keys.exists():
        stop(True, f"There are no signing keys in {keys.parent}. Create them with: securifu keys new")
    else:
        stop(json.loads(keys.read_text()).get("trial"), "The signing keys are trial keys from a local run. Make real ones with: securifu keys change")
        stop(stat.S_IMODE(keys.stat().st_mode) & 0o077, f"{keys} can be read by others. Run: chmod 600 {keys}")
    stop(not config.mails or "@" not in config.mail_from, "No mail server is set. Without SECURIFU_SMTP_HOST and SECURIFU_MAIL_FROM nobody can sign in.")
    refusal = post(config) if config.mails else ""
    stop(refusal, f"The {'way out for mails' if config.mail_door else f'mail server {config.smtp_host}:{config.smtp_port}'} does not let us in, so nobody can sign in. {refusal}")
    stop(not config.owners, "SECURIFU_OWNERS is empty. Nobody could go backstage and answer a teacher.")
    if not config.private:  # A customer's own installation sells nothing.
        off = [item["name"] for name, item in SERVICES.items() if name not in config.doors]
        look(off, f"Signing in with {' and '.join(off)} is off. It needs an id and a secret from the service, and this address to come back to: {config.site}/with/{next((name for name in SERVICES if name not in config.doors), 'google')}/back")
        old = (now().date() - datetime.date.fromisoformat(company._read("compare.json")["checked"])).days
        look(old > 60, f"The comparison with other kinds of training is {old} days old. Look at the pages of a few providers again, and change the prices and the day in company/compare.json. A comparison has to be true on the day when somebody reads it.")
        closed = [f"{item['by']}, {item['date']}" for item in company._read("place.json")["studies"].values() if not item["opened"]]
        look(closed, f"These figures come from press releases that nobody has opened from here: {'; '.join(closed)}. Compare them, ask Gartner whether you may quote them on a sales page, and set opened to true in company/place.json.")
        stop(not seller["name"], "Nobody is named as the seller in company/plans.json. That can be a company, or a person who sells in their own name. The law asks for it on the website.")
        firm = bool(re.search(r"(?i)\b(?:ltd|limited|llp|plc)\b", seller["name"]))
        names = {**({"number": "company number", "office": "registered office"} if firm else {"office": "address"}), "contact": "contact address"}
        for key, text in names.items():
            stop(not seller[key], f"The {text} of {seller['name'] or 'the seller'} is missing in company/plans.json. The law asks for it on the website.")
        look(not seller["vat"], "No VAT number is set. Leave it empty only if the seller is not registered for VAT.")
        for page in ("privacy", "terms"):
            text = (company.home / "legal" / f"{page}.md").read_text("utf-8")
            stop("Draft" in text.split("\n", 3)[2] if text.count("\n") > 2 else True, f"company/legal/{page}.md is still marked as a draft. Have it checked, then remove the line.")
            gaps = re.findall(r"\[([^\]]+)\](?!\()", text)
            stop(gaps, f"company/legal/{page}.md still has gaps to fill: {'; '.join(gaps)}")
        look(plans.get("members") and not plans["members"].get("agreed"), f"The pages say that Community is offered through {plans.get('members', {}).get('club')}, and that its members get a licence for free. The brand rules of OWASP ask for an arrangement with the OWASP Foundation. When you have it in writing, set agreed to true under members in company/plans.json.")
        look(not plans["approved"], "The prices are not approved, so nothing is on sale. Set approved to true in company/plans.json when you have decided.")
    if plans["approved"] and not config.private:
        stop(not re.match(r"(sk|rk)_live_", config.stripe_key), "The prices are approved and there is no live key for Stripe.")
        stop(not config.stripe_hook.startswith("whsec_"), "The prices are approved and there is no signing secret for messages from Stripe.")
        stop(set(config.prices) != {"individual", "individual_year", "business"}, "Set the Stripe price ids: SECURIFU_PRICE_INDIVIDUAL, SECURIFU_PRICE_INDIVIDUAL_YEAR and SECURIFU_PRICE_BUSINESS.")
        stop(not plans["vat_note"], "The plans page does not say whether prices include VAT. Consumers have to see the full price. Fill in vat_note in company/plans.json.")
        for difference in prices(config, plans) if config.stripe_key else ():
            stop(True, difference)
    if config.stripe_key and not config.private:
        offered = pays(config)
        look(offered is None, "Stripe does not say which ways to pay are switched on. Give the key the right to read payment method configurations.")
        look(offered is not None and "Google Pay" not in offered, "Google Pay is not switched on. Turn it on in the dashboard of Stripe under Settings, Payments, Payment methods. The payment page then offers it by itself to everybody who has a card in Google Pay.")
        look(config.stripe_tax and config.stripe_managed, "SECURIFU_STRIPE_TAX and SECURIFU_STRIPE_MANAGED are both on. When Stripe is the seller, it takes care of the VAT, so switch the first one off.")
        look(config.stripe_tax and not config.stripe_managed, "SECURIFU_STRIPE_TAX is on. With it, Stripe offers Google Pay and Apple Pay only to customers whose shipping address it knows, and our payment page asks for none. Decide which of the two you need.")
    feeds = json.loads((company.home / "feeds.json").read_text("utf-8"))["feeds"]
    unread = [feed["id"] for feed in feeds if not feed.get("read")]
    look(unread, f"These feeds were never read from here: {', '.join(unread)}. The first daily round shows whether their addresses are right.")
    unread = [source["label"] for source in company.sources.values() if not source.get("checked")]
    look(unread, f"Nobody has read these sources yet: {'; '.join(unread)}. Compare them with the lessons and write the day into company/sources.json.")
    unread = [f"{rule['name']} {rule['clause']}" for rule in company.crosswalk["rules"] if rule["basis"] != "text"]
    look(unread, f"The compliance map rests on summaries for {'; '.join(unread)}. Compare them with the texts. Then set basis to text in company/crosswalk.json.")
    problems = _problems(company, growth)
    drafts = sorted({problem.split(":")[0] for problem in problems if problem.endswith("still waits for your words")})
    look(drafts, f"These teachers are not finished, so their seats stay empty: {', '.join(drafts)}. See: securifu company check")
    others = [problem for problem in problems if problem.split(":")[0] not in drafts]
    stop(others, f"The teachers' files have {'a problem' if len(others) == 1 else f'{len(others)} problems'}. See: securifu company check")
    if growth:
        for name, clash in growth.clash.items():
            look(True, f"The file of {name} has new words that do not fit on top of the live edition: {clash[0]}.")
        wrong, last = growth.store.meta("wrong"), growth.store.meta("last_tick")
        stop(wrong, wrong)
        broken = [f"{row['id']}: {row['error']}" for row in growth.store.all("SELECT id, error FROM feeds WHERE error IS NOT NULL ORDER BY id") if row["id"] in {feed["id"] for feed in feeds}]
        look(broken, f"The last daily round could not read these feeds. {'; '.join(broken)}. If an address has changed, correct it in company/feeds.json.")
        look(config.live and (not last or last < later(days=-2)), f"The last daily round was {'on ' + last[:10] if last else 'never made'}. The command securifu rounds has to run beside the website.")
    stop(config.author and not importlib.util.find_spec("anthropic"), "SECURIFU_AUTHOR is on, but the package anthropic is missing. Build the image with WITH_AUTHOR=yes, or install it.")
    look(config.author and not os.environ.get("ANTHROPIC_API_KEY"), "SECURIFU_AUTHOR is on, and ANTHROPIC_API_KEY is not set. Without another way to sign in, the author model stays silent.")
    look(not config.author, "SECURIFU_AUTHOR is off. Teachers still follow the news and notice what players miss. Only the deeper drafts and free answers need the author model.")
    look(config.data.exists() and shutil.disk_usage(config.data).free < 2_000_000_000, "Less than 2 GB are free where the data live.")
    return found
