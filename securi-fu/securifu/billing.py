"""Payment through Stripe Checkout. Card data never touches our server.

A message from Stripe only tells us that something changed. What a customer has paid for, we read from
Stripe itself, so the order and number of messages does not matter.
"""

import datetime
import functools
import hashlib
import hmac
import json
import re
import urllib.error
import urllib.request
from urllib.parse import urlencode

from .canon import loads
from .house import Refused
from .store import now, stamp

API = "https://api.stripe.com/v1/"
VERSION = "2025-03-31.basil"  # Otherwise Stripe answers in the format of the year in which the account was made.
GRACE = 5 * 86400  # Seconds between the end of a paid period and the fall back to the free plan.
WALLETS = {"google_pay": "Google Pay", "apple_pay": "Apple Pay"}  # What Stripe calls them, and what people do


def talk(config, method, path, fields=None):
    """One request to Stripe."""
    request = urllib.request.Request(API + path, urlencode(fields).encode() if fields else None, {"Authorization": f"Bearer {config.stripe_key}", "Stripe-Version": VERSION, "User-Agent": "securifu/4"}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=20) as answer:
            return json.loads(answer.read(2_000_000))
    except (OSError, ValueError, urllib.error.HTTPError):
        raise Refused("The payment service did not answer. Nothing was charged. Try again in a few minutes.", 502) from None


def steps_of(plan, kind):
    return next(chair["steps"] for chair in plan["chairs"] if chair["id"] == kind)


def yearly(plan, full, staff=0):
    """What a plan costs in a year. The first full chairs cost the full price, and those after a step cost less."""
    total = plan.get("base", 0)
    for steps, count in ((steps_of(plan, "full"), full), (steps_of(plan, "staff"), staff)):
        for step, after in zip(steps, [*steps[1:], None]):
            total += max(0, min(count, after["from"] - 1 if after else count) - step["from"] + 1) * step["price"] * 12
    return total


def compare(config, plans, call=None):
    """Does Stripe charge what the website says? Returns every difference as a sentence."""
    out, money = [], lambda pence: "nothing" if pence is None else f"{pence / 100:.2f}"
    if "business" in config.prices and "staff" not in config.prices:
        out.append("There is a price for full chairs and none for staff chairs. Set SECURIFU_PRICE_STAFF.")
    for name, number in sorted(config.prices.items()):
        plan = next(plan for plan in plans["plans"] if plan["id"] == ("business" if name == "staff" else name.removesuffix("_year")))
        if name == "staff":
            plan = {"price": steps_of(plan, "staff")[0]["price"] * 12, "year": 0}
        pounds, every = (plan["year"], "year") if name.endswith("_year") else (plan["price"], "month")
        try:
            found = (call or functools.partial(talk, config))("GET", f"prices/{number}" + ("?expand%5B%5D=tiers" if name == "business" else ""))
        except Refused:
            out.append(f"Stripe does not know the price for {name}, or it did not answer.")
            continue
        if name == "business":
            wanted = [(after["from"] - 1 if after else None, step["price"] * 1200) for step, after in zip(steps_of(plan, "full"), [*steps_of(plan, "full")[1:], None])]
            have = [(tier.get("up_to"), tier.get("unit_amount")) for tier in found.get("tiers") or []]
            if have != wanted or found.get("tiers_mode") != "graduated" or str(found.get("currency", "")).upper() != plans["currency"] or (found.get("recurring") or {}).get("interval") != "year" or not found.get("active"):
                out.append(f"The price for business in Stripe has to be active, graduated, in {plans['currency']} and by the year, with these steps: " + ", ".join(f"{money(pence)} {'from there on' if last is None else f'up to {last} people'}" for last, pence in wanted) + ".")
            continue
        every = "year" if name == "staff" else every
        have = found.get("unit_amount"), str(found.get("currency", "")).upper(), (found.get("recurring") or {}).get("interval")
        if have != (pounds * 100, plans["currency"], every) or not found.get("active"):
            out.append(f"The website asks {pounds}.00 {plans['currency']} a {every} for {name}. Stripe has {money(have[0])} {have[1]} a {have[2]}{'' if found.get('active') else ', switched off'}.")
    return out


def wallets(config, call=None):
    """Which wallets the payment page offers next to a card, or None when Stripe does not say. Nothing here decides that. The page shows what is switched on in the dashboard, so we look there. When Stripe is the seller, its page has both."""
    if config and config.stripe_managed:
        return list(WALLETS.values())
    try:
        found = (call or functools.partial(talk, config))("GET", "payment_method_configurations?limit=100")
    except Refused:
        return None
    usual = next((item for item in found.get("data") or [] if item.get("is_default") and item.get("active") and not item.get("application")), {})
    return [name for key, name in WALLETS.items() if (usual.get(key) or {}).get("available")]


class Billing:
    def __init__(self, academy, call=None):
        self.academy, self.config, self.house, self.store = academy, academy.config, academy.house, academy.store
        self._call = call or functools.partial(talk, self.config)

    def ready(self):
        """On sale only when the seller approved the prices and everything for a payment is in place."""
        return bool(self.academy.company.plans["approved"] and self.config.stripe_key and self.config.stripe_hook and self.config.prices)

    def look(self, *_):
        """Ask Stripe once a day what people can pay with, so that the website promises nothing else."""
        found = wallets(self.config, self._call) if self.config.stripe_key else None
        if found is not None:
            self.store.meta("wallets", json.dumps(found))
        return found

    def ways(self):
        """What people pay with today, for the page with the prices. And from whom they buy, when that is not the maker."""
        ways = ["a card", *json.loads(self.store.meta("wallets") or "[]")]
        seller = " Stripe sells the licence for us under the name Link. It writes the invoice, takes care of the VAT and answers questions about the payment." if self.config.stripe_managed else ""
        return f"You pay with {', '.join(ways[:-1])}{' or ' if len(ways) > 1 else ''}{ways[-1]} on a page of Stripe, and we never see the number of your card.{seller}"

    def _count(self, org, found, people, staff):
        """Whether these numbers of chairs are enough for everybody who is there."""
        least = found["limits"].get("min_people", 1)
        if not all(type(number) is int and 0 <= number <= 5000 for number in (people, staff)) or people < 1 or people + staff < least:
            raise Refused(f"Choose at least {least} chairs, and one of them has to be a full chair. The most is 5000.")
        used = max(self.house.used(org), -(-self.house.used(org, "agent") // found["limits"]["agents"]))
        if used > people or self.house.used(org, "staff") > staff:
            raise Refused(f"You have {self.house.used(org)} people with full chairs, {self.house.used(org, 'staff')} with staff chairs and {self.house.used(org, 'agent')} agents. That needs at least {used} full chairs and {self.house.used(org, 'staff')} staff chairs.")

    def checkout(self, org, person, address, plan, people, by_year=False, staff=0):
        """Open a payment page for a plan. Returns its address."""
        self.house.need(org, person, "owner")
        if not self.ready():
            raise Refused("Nothing is on sale yet.", 503)
        row, found = self.house.org(org), self.company_plan(plan)
        price = self.config.prices.get("individual_year" if plan == "individual" and by_year else plan)
        if not price:
            raise Refused("This plan is not sold online. Write to us.")
        if row["subscription"] and row["paid_until"] and row["paid_until"] > stamp():
            raise Refused("You already have a plan. Change it on the payment page of your account.", 409)
        if plan == "business":
            self._count(org, found, people, staff)
            if staff and "staff" not in self.config.prices:
                raise Refused("Staff chairs are not sold online yet. Write to us.")
        fields = {"mode": "subscription", "line_items[0][price]": price, "line_items[0][quantity]": people if plan == "business" else 1, "client_reference_id": org,
                  "subscription_data[metadata][org]": org, "billing_address_collection": "required",
                  "success_url": f"{self.academy.site}/app#plan", "cancel_url": f"{self.academy.site}/plans"}
        if plan == "business" and staff:
            fields.update({"line_items[1][price]": self.config.prices["staff"], "line_items[1][quantity]": staff})
        if self.config.stripe_managed:  # Stripe is the seller. It collects numbers, names and taxes itself and refuses to be told how.
            fields["managed_payments[enabled]"] = "true"
        else:
            fields["tax_id_collection[enabled]"] = "true"
            if self.config.stripe_tax:
                fields["automatic_tax[enabled]"] = "true"
        if row["customer"]:
            fields.update({"customer": row["customer"], **({} if self.config.stripe_managed else {"customer_update[name]": "auto", "customer_update[address]": "auto"})})
        else:
            fields["customer_email"] = address
        return self._address(self._call("POST", "checkout/sessions", fields))

    def company_plan(self, plan):
        found = self.academy.company.plan(plan)
        if not found or not found["price"]:
            raise Refused("There is no such plan to buy.")
        return found

    def change(self, org, person, people, staff):
        """More or fewer chairs in a plan that is paid already. What is added is paid at once, for the rest of the year. What goes is credited to the next invoice."""
        self.house.need(org, person, "owner")
        row = self.house.org(org)
        if row["plan"] != "business" or not row["subscription"] or not self.config.stripe_key:
            raise Refused("There is no plan here that can be changed online.", 409)
        self._count(org, self.company_plan("business"), people, staff)
        found, fields = self._call("GET", f"subscriptions/{row['subscription']}"), {"proration_behavior": "always_invoice", "payment_behavior": "error_if_incomplete"}
        items = {item["price"]["id"]: item for item in found["items"]["data"]}
        for place, (name, count) in enumerate((("business", people), ("staff", staff))):
            old = items.get(self.config.prices.get(name))
            if old:
                fields.update({f"items[{place}][id]": old["id"], **({f"items[{place}][quantity]": count} if count else {f"items[{place}][deleted]": "true"})})
            elif count:
                if name not in self.config.prices:
                    raise Refused("Staff chairs are not sold online yet. Write to us.")
                fields.update({f"items[{place}][price]": self.config.prices[name], f"items[{place}][quantity]": count})
        self._call("POST", f"subscriptions/{row['subscription']}", fields)
        return self.sync(row["subscription"])

    def portal(self, org, person):
        """The page where a customer changes cards, sees invoices, or cancels."""
        self.house.need(org, person, "owner")
        row = self.house.org(org)
        if not row["customer"] or not self.config.stripe_key:
            raise Refused("There is nothing to manage yet.", 409)
        return self._address(self._call("POST", "billing_portal/sessions", {"customer": row["customer"], "return_url": f"{self.academy.site}/app#plan"}))

    def must_be_over(self, org):
        """Before an organisation closes: its plan must not go on costing money."""
        if org["customer"] and self.config.stripe_key:  # All of them, because the house may have got another plan since then.
            found = self._call("GET", f"subscriptions?customer={org['customer']}&status=all&limit=100")["data"]
            if any(item["status"] in ("active", "trialing", "past_due", "unpaid") and not item.get("cancel_at_period_end") and not item.get("cancel_at") for item in found):
                raise Refused(f"{org['name']} still has a plan that is paid again and again. Cancel it first: Settings, Plan, Cards, people and invoices.", 409)

    def _address(self, answer):
        url = str(answer.get("url", ""))
        if not re.match(r"https://(checkout|billing)\.stripe\.com/", url):
            raise Refused("The payment service sent an address that we do not trust.", 502)
        return url

    # ---- messages from Stripe

    def hook(self, raw, signature):
        """Check one message and, if it is about a subscription, read the truth from Stripe. Returns what happened."""
        if not self.config.stripe_hook:
            raise Refused("Payments are not set up.", 503)
        parts = [part.split("=", 1) for part in (signature or "").split(",") if "=" in part]
        moment = next((value for key, value in parts if key.strip() == "t" and value.isdigit()), None)
        wanted = hmac.new(self.config.stripe_hook.encode(), f"{moment}.".encode() + raw, hashlib.sha256).hexdigest()
        if not moment or abs(now().timestamp() - int(moment)) > 300 or not any(hmac.compare_digest(value, wanted) for key, value in parts if key.strip() == "v1"):
            raise Refused("This message is not from Stripe.", 400)
        event = loads(raw)
        if self.store.one("SELECT 1 FROM events WHERE id=?", event["id"]):
            return "seen"
        thing, kind = event["data"]["object"], event["type"]
        number = thing.get("id") if kind.startswith("customer.subscription.") else thing.get("subscription") if kind == "checkout.session.completed" else None
        done = self.sync(number) if number else "ignored"
        with self.store.tx() as db:  # Last, so a message that failed half-way is handled again when Stripe repeats it.
            db.execute("INSERT OR IGNORE INTO events VALUES(?,?)", (event["id"], stamp()))
        return done

    def sync(self, number):
        """Set an organisation's plan to what Stripe says about its subscription."""
        if not re.fullmatch(r"sub_[A-Za-z0-9]{6,80}", str(number)):
            raise Refused("This is not a subscription.")
        found = self._call("GET", f"subscriptions/{number}")
        org, names = (found.get("metadata") or {}).get("org"), {price: name.removesuffix("_year") for name, price in self.config.prices.items()}
        items = {names.get(item["price"]["id"]): item for item in found["items"]["data"]}
        row, plan = self.store.one("SELECT * FROM orgs WHERE id=?", org), next((name for name in ("business", "individual") if name in items), None)
        item = items.get(plan)
        if not row or not plan:
            return "unknown"
        if row["subscription"] != number and found["status"] not in ("active", "trialing") and (row["subscription"] or found["status"] != "past_due"):
            return "old"  # Another subscription than the one that counts here. It ended after a new one began, or after the house got its plan in another way.
        if found["status"] in ("active", "trialing", "past_due"):
            edge = "current_period_start" if found["status"] == "past_due" else "current_period_end"  # Nobody has paid for the period that has begun.
            until = found.get(edge) or item[edge]
            people = item["quantity"] if plan == "business" else 1
            self.house.set_plan(org, plan, people, "stripe", found["customer"], number, _moment(until + GRACE), staff=items["staff"]["quantity"] if "staff" in items else 0)
            return "active"
        if row["plan"] != "community":
            self.house.set_plan(org, "community", 1, "stripe", found["customer"], number, None)
        return "ended"


def _moment(seconds):
    return stamp(datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc))
