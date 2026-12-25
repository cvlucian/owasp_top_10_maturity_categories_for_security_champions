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
GRACE = 5 * 86400  # Seconds between the end of a paid period and the fall back to the free plan.


def talk(config, method, path, fields=None):
    """One request to Stripe."""
    request = urllib.request.Request(API + path, urlencode(fields).encode() if fields else None, {"Authorization": f"Bearer {config.stripe_key}", "User-Agent": "securifu/4"}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=20) as answer:
            return json.loads(answer.read(2_000_000))
    except (OSError, ValueError, urllib.error.HTTPError):
        raise Refused("The payment service did not answer. Nothing was charged. Try again in a few minutes.", 502) from None


def compare(config, plans, call=None):
    """Does Stripe charge what the website says? Returns every difference as a sentence."""
    out, money = [], lambda pence: "nothing" if pence is None else f"{pence / 100:.2f}"
    for name, number in sorted(config.prices.items()):
        plan = next(plan for plan in plans["plans"] if plan["id"] == name.removesuffix("_year"))
        pounds, every = (plan["year"], "year") if name.endswith("_year") else (plan["price"] * 12, "year") if name == "business" else (plan["price"], "month")
        try:
            found = (call or functools.partial(talk, config))("GET", f"prices/{number}")
        except Refused:
            out.append(f"Stripe does not know the price for {name}, or it did not answer.")
            continue
        have = found.get("unit_amount"), str(found.get("currency", "")).upper(), (found.get("recurring") or {}).get("interval")
        if have != (pounds * 100, plans["currency"], every) or not found.get("active"):
            out.append(f"The website asks {pounds}.00 {plans['currency']} a {every} for {name}. Stripe has {money(have[0])} {have[1]} a {have[2]}{'' if found.get('active') else ', switched off'}.")
    return out


class Billing:
    def __init__(self, academy, call=None):
        self.academy, self.config, self.house, self.store = academy, academy.config, academy.house, academy.store
        self._call = call or functools.partial(talk, self.config)

    def ready(self):
        """On sale only when the seller approved the prices and everything for a payment is in place."""
        return bool(self.academy.company.plans["approved"] and self.config.stripe_key and self.config.stripe_hook and self.config.prices)

    def checkout(self, org, person, address, plan, chairs, yearly=False):
        """Open a payment page for a plan. Returns its address."""
        self.house.need(org, person, "owner")
        if not self.ready():
            raise Refused("Nothing is on sale yet.", 503)
        row, found = self.house.org(org), self.company_plan(plan)
        price = self.config.prices.get("individual_year" if plan == "individual" and yearly else plan)
        if not price:
            raise Refused("This plan is not sold online. Write to us.")
        if row["subscription"] and row["paid_until"] and row["paid_until"] > stamp():
            raise Refused("You already have a plan. Change it on the payment page of your account.", 409)
        least = found["limits"].get("min_chairs", 1)
        if not isinstance(chairs, int) or isinstance(chairs, bool) or not least <= chairs <= 5000:
            raise Refused(f"Choose a number of chairs from {least} to 5000.")
        used = self.store.one("SELECT COUNT(*) AS n FROM chairs WHERE org=? AND left IS NULL", org)["n"]
        if plan == "business" and used > chairs:
            raise Refused(f"You use {used} chairs. Choose at least that many.")
        fields = {"mode": "subscription", "line_items[0][price]": price, "line_items[0][quantity]": chairs if plan == "business" else 1, "client_reference_id": org,
                  "subscription_data[metadata][org]": org, "billing_address_collection": "required", "tax_id_collection[enabled]": "true",
                  "success_url": f"{self.academy.site}/app#plan", "cancel_url": f"{self.academy.site}/plans"}
        if self.config.stripe_tax:
            fields["automatic_tax[enabled]"] = "true"
        if row["customer"]:
            fields.update({"customer": row["customer"], "customer_update[name]": "auto", "customer_update[address]": "auto"})
        else:
            fields["customer_email"] = address
        return self._address(self._call("POST", "checkout/sessions", fields))

    def company_plan(self, plan):
        found = self.academy.company.plan(plan)
        if not found or not found["price"]:
            raise Refused("There is no such plan to buy.")
        return found

    def portal(self, org, person):
        """The page where a customer changes cards, chairs and plans, or cancels."""
        self.house.need(org, person, "owner")
        row = self.house.org(org)
        if not row["customer"] or not self.config.stripe_key:
            raise Refused("There is nothing to manage yet.", 409)
        return self._address(self._call("POST", "billing_portal/sessions", {"customer": row["customer"], "return_url": f"{self.academy.site}/app#plan"}))

    def must_be_over(self, org):
        """Before an organisation closes: its plan must not go on costing money."""
        if org["subscription"] and self.config.stripe_key:
            found = self._call("GET", f"subscriptions/{org['subscription']}")
            if found["status"] in ("active", "trialing", "past_due", "unpaid") and not found.get("cancel_at_period_end") and not found.get("cancel_at"):
                raise Refused(f"{org['name']} still has a plan that is paid again and again. Cancel it first: Settings, Plan, Cards, chairs and invoices.", 409)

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
        org, item = (found.get("metadata") or {}).get("org"), found["items"]["data"][0]
        row = self.store.one("SELECT * FROM orgs WHERE id=?", org)
        plan = {price: name.removesuffix("_year") for name, price in self.config.prices.items()}.get(item["price"]["id"])
        if not row or not plan:
            return "unknown"
        if row["subscription"] and row["subscription"] != number and found["status"] not in ("active", "trialing"):
            return "old"  # An earlier subscription ended after a new one began.
        if found["status"] in ("active", "trialing", "past_due"):
            edge = "current_period_start" if found["status"] == "past_due" else "current_period_end"  # Nobody has paid for the period that has begun.
            until = found.get(edge) or item[edge]
            chairs = item["quantity"] if plan == "business" else self.academy.company.plan(plan)["limits"]["chairs"]
            self.house.set_plan(org, plan, chairs, "stripe", found["customer"], number, _moment(until + GRACE))
            return "active"
        if row["plan"] != "community":
            self.house.set_plan(org, "community", 1, "stripe", found["customer"], number, None)
        return "ended"


def _moment(seconds):
    return stamp(datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc))
