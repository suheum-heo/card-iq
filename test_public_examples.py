"""Offline issuer benchmarks. Expected outcomes live in validation/reference.py."""

import json
import unittest
from datetime import date
from decimal import Decimal as D
from app import (
    Purchase,
    Statement,
    cards_by_name,
    evaluate,
    reconcile,
    simulate,
    compare,
)
from planning import optimize
from billing import Billing
from validation.reference import cards, US_BANK_RUNS


def purchase(category, amount=100, day="2026-10-12", **fields):
    return Purchase(day=day, category=category, amount=amount, **fields)


def solve(card, rows, **kwargs):
    return optimize(
        [card],
        rows,
        1,
        kwargs.get("new", False),
        {card["name"]: D(1)},
        evaluate,
        kwargs.get("opened", {}),
        kwargs.get("billing", Billing()),
    )


def report(name, rows, **fields):
    text = "Date,Category,Amount,Merchant\n" + "\n".join(
        f"{r.day},{r.category},{r.amount},{r.merchant}" for r in rows
    )
    return json.loads(reconcile(Statement(card=name, purchases=text, **fields)).body)


class PublicReference(unittest.TestCase):
    def test_coverage(self):
        self.assertEqual(len(cards), 30)
        self.assertEqual({c.name for c in cards}, set(cards_by_name))
        for ref in cards:
            with self.subTest(card=ref.name):
                card = cards_by_name[ref.name]
                self.assertEqual(card["annual"], ref.fee)
                self.assertEqual(card["source"], ref.source)
                self.assertEqual(
                    set(ref.expected) - {"Other"},
                    {r["category"] for r in card["rules"]} - {"Rent"},
                )
                self.assertEqual(
                    bool(card.get("cash")), ref.unit in ("USD", "REI reward dollars")
                )

    def test_every_public_rate(self):
        # Normalize points to one cent here to isolate earning from redemption assumptions.
        for ref in cards:
            card = cards_by_name[ref.name]
            rows = []
            expected_total = 0
            for category, earned in ref.expected.items():
                with self.subTest(card=ref.name, category=category):
                    tx = purchase(category, valuations={ref.name: D(1)})
                    rows.append(tx)
                    result = next(r for r in compare(tx) if r["name"] == ref.name)
                    expected_cents = int(
                        D(str(earned)) * (100 if card.get("cash") else 1)
                    )
                    credit = (
                        10000
                        if category == "Chase hotel"
                        and ref.name == "Chase Sapphire Preferred"
                        else 0
                    )
                    self.assertEqual(result["credit"], credit)
                    self.assertEqual(result["net"], expected_cents + credit)
                    checked = report(ref.name, [tx], recorded=earned)
                    self.assertEqual(checked["difference"], 0)
                    self.assertEqual(checked["checked"], 0)
                    expected_total += expected_cents + credit
            with self.subTest(portfolio=ref.name):
                self.assertEqual(simulate(rows, [ref.name])[1]["net"], expected_total)
                outcome = solve(card, rows)
                self.assertTrue(outcome["optimal"])
                self.assertEqual(outcome["net"], expected_total - ref.fee * 100)

    def test_capital_one_education_examples(self):
        for ref in cards:
            if ref.name.startswith("Capital One Quicksilver"):
                self.assertEqual(
                    report(ref.name, [purchase("Other", 1000)])["total"], 15
                )
            if ref.name.startswith("Capital One Savor"):
                self.assertEqual(report(ref.name, [purchase("Dining")])["total"], 3)

    def test_rei_calculator(self):
        name = "REI Co-op Mastercard"
        rows = []
        for m in range(1, 13):
            month = [
                purchase("Other", 200, date(2026, m, 10)),
                purchase("REI", 1300, date(2026, m, 11)),
            ]
            rows.extend(month)
            statement = report(name, month)
            self.assertEqual(statement["unit"], "REI reward dollars")
            self.assertEqual(statement["total"], 68)
        self.assertEqual(simulate(rows, [name])[1]["net"], 81600)
        self.assertEqual(solve(cards_by_name[name], rows)["net"], 81600)

    def test_us_bank_calculator(self):
        name = "U.S. Bank Altitude Connect"
        categories = ["US Bank prepaid", "Travel", "Gas", "Dining", "Other"]
        for monthly, annual in US_BANK_RUNS:
            with self.subTest(monthly=monthly):
                rows = [
                    purchase(cat, spend, date(2026, m, 12))
                    for m in range(1, 13)
                    for cat, spend in zip(categories, monthly)
                    if spend
                ]
                result = solve(cards_by_name[name], rows, new=True)
                self.assertEqual(simulate(rows, [name])[1]["net"], annual)
                self.assertEqual(result["cards"][0]["rewards"], annual)
                self.assertEqual(
                    result["net"], annual + (20000 if 3 * sum(monthly) >= 1000 else 0)
                )

    def test_bilt_published_examples(self):
        for name in ("Bilt Blue", "Bilt Obsidian", "Bilt Palladium"):
            with self.subTest(account=name):
                # April 9 represents the issuer's aggregate everyday spend.
                rows = [
                    purchase("Rent", 2000, "2026-04-05"),
                    purchase("Other", 1500, "2026-04-09"),
                ]
                b = Billing(close=27)
                self.assertEqual(report(name, rows, billing=b)["housing"], 2000)
                self.assertEqual(
                    solve(cards_by_name[name], rows, billing=b)["cards"][0]["cycles"][
                        0
                    ]["points"],
                    2000,
                )
                b = Billing(close=27, flexible=True, cash=6000)
                self.assertEqual(report(name, rows[:1], billing=b)["housing"], 2000)
                self.assertEqual(
                    solve(cards_by_name[name], rows[:1], billing=b)["cards"][0][
                        "cycles"
                    ][0]["used"],
                    6000,
                )
        r = solve(
            cards_by_name["Bilt Palladium"], [purchase("Other", 500, "2026-05-01")]
        )
        self.assertEqual(r["cards"][0]["rent_day"], 1000)

    def test_spend_thresholds(self):
        for ref in cards:
            if not ref.offer:
                continue
            value, award = ref.offer
            currency = "value" if ref.unit == "USD" else "points"
            period = (
                {"days": 90}
                if ref.name == "U.S. Bank Altitude Connect"
                else {"months": 3}
            )
            spec = {"threshold": value, currency: award, **period}
            card = cards_by_name[ref.name]
            if "welcome" in card:
                self.assertEqual(card["welcome"], spec)
            else:
                card = {
                    **card,
                    "welcome": spec,
                }  # Isolated offer scenario, never mutate catalog.
            for amount, day, eligible in [
                (D(value) - D(".01"), "2026-01-20", False),
                (value, "2026-03-31", True),
                (value, "2026-04-01", False),
            ]:
                with self.subTest(card=ref.name, amount=amount, day=day):
                    result = solve(card, [purchase("Other", amount, day)], new=True)
                    self.assertEqual(
                        result["cards"][0]["bonus"],
                        award * (100 if currency == "value" else 1) if eligible else 0,
                    )

    def test_merchant_exclusions(self):
        for name in (
            "Capital One Savor",
            "Capital One SavorOne",
            "Capital One Savor Student",
            "Chase Sapphire Preferred",
            "U.S. Bank Altitude Connect",
        ):
            for store in ("Walmart", "Target"):
                with self.subTest(name=name, store=store):
                    row = purchase("Online groceries", merchant=store)
                    self.assertEqual(
                        report(name, [row])["total"],
                        1 if name.startswith("Capital One") else 100,
                    )

    def test_shared_limit(self):
        for name, cap, rate, base in [
            ("Southwest Rapid Rewards Premier", 8000, 2, 1),
            ("Marriott Bonvoy Bountiful", 15000, 4, 2),
        ]:
            with self.subTest(name=name):
                rows = [purchase("Dining", cap - 10), purchase("Groceries", 20)]
                expected = cap * rate + 10 * base
                self.assertEqual(report(name, rows)["total"], expected)
                self.assertEqual(
                    solve(cards_by_name[name], rows)["cards"][0]["rewards"], expected
                )

    def test_all_partner_balances(self):
        from app import Trip, travel
        from fastapi import HTTPException

        partners = {
            "Marriott Bonvoy",
            "World of Hyatt",
            "United MileagePlus",
            "Virgin Atlantic Flying Club",
            "Flying Blue",
            "JetBlue TrueBlue",
        }
        for name in [
            "Chase Sapphire Preferred",
            "Bilt Blue",
            "Bilt Obsidian",
            "Bilt Palladium",
        ]:
            for amount in [1000, 2000, 25000]:
                with self.subTest(card=name, amount=amount):
                    results = travel(Trip(card=name, points=amount, elite=True))
                    balances = {
                        r["path"][-1]: r["points"]
                        for r in results
                        if len(r["path"]) > 1
                    }
                    target = dict.fromkeys(partners, amount)
                    if name.startswith("Chase"):
                        target["World of Hyatt"] = amount * 3 // 4
                    self.assertEqual(balances, target)
            with self.assertRaises(HTTPException):
                travel(Trip(card=name, points=2500))
            if name.startswith("Bilt"):
                with self.assertRaises(HTTPException):
                    travel(Trip(card=name, points=1000))
                self.assertEqual(len(travel(Trip(card=name, points=2000))), 7)

    def test_cash_rounding_and_statement_totals(self):
        # Synthetic rounding hypotheses, not attributed to an issuer.
        for ref in cards:
            if ref.unit not in ("USD", "REI reward dollars"):
                continue
            rows = [purchase("Other", 1) for _ in range(5)]
            checked = report(ref.name, rows)
            with self.subTest(card=ref.name):
                self.assertEqual(
                    checked["total"], 0.1 if ref.expected["Other"] == 1.5 else 0.05
                )
                self.assertEqual(
                    checked["aggregate"], 0.08 if ref.expected["Other"] == 1.5 else 0.05
                )
                self.assertEqual(checked["checked"], 0)
                self.assertIsNone(checked["recorded"])

    def test_foreign_fee_waivers(self):
        for ref in cards:
            if ref.source not in (
                "https://www.capitalone.com/credit-cards/compare/",
                "https://support.biltrewards.com/hc/en-us/articles/42897766682381-Bilt-Card-2-0-Program-Overview",
                "https://www.capitalone.com/credit-cards/rei/",
            ) and ref.name not in (
                "Chase Sapphire Preferred",
                "U.S. Bank Altitude Connect",
            ):
                continue
            with self.subTest(card=ref.name):
                self.assertEqual(
                    evaluate(
                        cards_by_name[ref.name], purchase("Other", 5000, foreign=True)
                    )["fee"],
                    0,
                )
