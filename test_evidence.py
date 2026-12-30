"""Independent synthetic merchant, posting and expiry checks."""

import unittest
from datetime import date
import json
from fastapi import HTTPException
from app import Purchase, cards_by_name, evaluate, reconcile, Statement, plan, Plan
from billing import expires
from imports import preview, ImportFile


def check(csv, card="Chase Sapphire Preferred", **settings):
    return json.loads(reconcile(Statement(card=card, purchases=csv, **settings)).body)


class Evidence(unittest.TestCase):
    def test_alias_boundaries(self):
        for m in [
            "WM SUPERCENTER #1234 WA",
            "WAL-MART 123",
            "Target T-1234 Seattle",
            "Costco WHSE #44",
            "SAM’S CLUB #5",
            "BJ'S WHOLESALE CLUB 123",
        ]:
            p = Purchase(
                day="2026-10-15", amount=20, category="Online groceries", merchant=m
            )
            self.assertEqual(
                evaluate(cards_by_name["Chase Sapphire Preferred"], p)["units"], 20, m
            )
        for m in [
            "Target Fitness",
            "Shell Books",
            "Coffee near Walmart",
            "Costco Travel",
            "Amazon",
        ]:
            p = Purchase(day="2026-10-15", amount=20, merchant=m)
            self.assertEqual(p.category, "Other", m)
            self.assertEqual(
                evaluate(
                    cards_by_name["Chase Sapphire Preferred"],
                    p.model_copy(update={"category": "Online groceries"}),
                )["units"],
                60,
                m,
            )

    def test_paths(self):
        for merchant, code, label, expected in [
            ("Starbucks #400", "", "", "Dining"),
            ("Kroger #7", "5912", "", "Drugstores"),
            ("Whole Foods Market", "9999", "", "Other"),
            ("Trader Joe’s", "", "", "Groceries"),
            ("Shell Oil 123", "5411", "Dining", "Dining"),
            ("CVS PHARMACY #29", "", "", "Drugstores"),
            ("Safeway", "5300", "", "Other"),
            ("Costco Gas #12", "", "", "Gas"),
        ]:
            csv = f"Date,Debit,Description,MCC,Category\n2026-12-10,20,{merchant},{code},{label}"
            self.assertEqual(
                preview(ImportFile(text=csv))["rows"][0].split(",")[2], expected
            )
            self.assertEqual(check(csv)["rows"][0]["category"], expected)
            self.assertEqual(
                Purchase(
                    day="2026-12-10",
                    amount=20,
                    category=label or "Auto",
                    mcc=code,
                    merchant=merchant,
                ).category,
                expected,
            )

    def test_issuer_exclusions(self):
        for name in [
            "Capital One Savor",
            "Aeroplan Card",
            "IHG One Rewards",
            "Southwest Rapid Rewards Premier",
            "Marriott Bonvoy Bountiful",
            "Marriott Bonvoy Bold",
        ]:
            row = check(
                "Date,Amount,Description,MCC\n2026-12-03,10,WM SUPERCENTER #541,5411",
                name,
            )["rows"][0]
            self.assertEqual(row["reason"], "Merchant excluded", name)

    def test_methods(self):
        csv = "Date,Amount,Category\n2026-12-03,2.50,Other\n2026-12-04,2.50,Other\n2026-12-05,1.50,Dining"
        r = check(csv, recorded=10)
        self.assertEqual(
            [s["total"] for s in r["scenarios"]], [11, 10, 10, 8, 9, 10, 8, 9, 9]
        )
        self.assertEqual(check(csv, method="even")["difference"], None)
        self.assertEqual(check(csv, method="truncate")["total"], 8)
        self.assertEqual(check(csv, rounding="hundredths")["total"], 9.5)

    def test_all_cards_cash_and_points(self):
        for name, card in cards_by_name.items():
            for method in ["nearest", "even", "truncate"]:
                r = check(
                    "Date,Amount,Category\n2026-12-03,2.50,Other", name, method=method
                )
                self.assertEqual(len(r["scenarios"]), 9)
                self.assertEqual(r["step"], "0.01" if card.get("cash") else "1")
                self.assertEqual(
                    r["total"],
                    next(v["total"] for v in r["scenarios"] if v["method"] == method),
                )

    sample = "Date,Amount,ID,Type,Original ID,Category,Points\n2026-12-02,50,p,Sale,,Dining,150\n2026-12-05,-10,r,Refund,p,,-30"

    def test_returns(self):
        r = check(self.sample)
        self.assertEqual((r["total"], r["matched"], r["observed"]), (120, 1, 120))
        self.assertEqual(
            check(self.sample + "\n2026-12-06,-40,r2,Return,p,,-120")["total"], 0
        )
        self.assertEqual(check(self.sample[:-3])["checked"], 0)
        self.assertEqual(
            check(self.sample[:-3], rewards="ID,Points\nr,-30")["matched"], 1
        )
        for csv in [
            self.sample.replace("-10", "-51"),
            self.sample.replace("Refund,p", "Refund,x"),
            self.sample.replace(",r,", ",p,"),
            self.sample.replace("-30", "30"),
            self.sample.replace("12-05", "12-01"),
            self.sample.replace("Dining", "Chase hotel"),
        ]:
            with self.assertRaises(HTTPException):
                check(csv)

    def test_issuer_dates_and_fifo(self):
        # https://support.biltrewards.com/hc/en-us/articles/40132420650509-Bilt-Cash
        for earned, deadline in [
            ("2026-10-10", "2027-10-31"),
            ("2026-02-07", "2027-02-28"),
            ("2027-02-12", "2028-02-29"),
        ]:
            self.assertEqual(expires(date.fromisoformat(earned)).isoformat(), deadline)
        b = dict(
            flexible=True,
            legacy=True,
            awards=[
                dict(earned="2026-10-10", cents=150),
                dict(earned="2026-02-07", cents=300),
            ],
        )
        rows = [
            dict(category="Rent", day=d, amount=a)
            for d, a in [("2027-02-28", 60), ("2027-03-01", 100)]
        ]
        ledger = plan(
            Plan(
                history=rows,
                cards=["Bilt Blue"],
                opened={"Bilt Blue": "2026-01-01"},
                billing=b,
            )
        )["cards"][0]["cycles"]
        self.assertEqual(
            [(r["points"], r["expired"], r["balance"]) for r in ledger],
            [(60, 120, 150), (50, 0, 0)],
        )
        r = check(
            "Date,Amount,Category\n2027-02-28,60,Rent\n2027-03-01,100,Rent",
            "Bilt Blue",
            opened="2026-01-01",
            billing=b,
        )
        self.assertEqual((r["housing"], r["expired"]), (110, 120))

    def test_hyatt_dates(self):
        from app import travel, Trip

        def points(opened, transfer):
            routes = travel(
                Trip(
                    card="Chase Sapphire Preferred",
                    points=1000,
                    opened=opened,
                    transfer=transfer,
                )
            )
            return next(
                r["points"] for r in routes if r["path"][-1] == "World of Hyatt"
            )

        self.assertEqual(points("2026-06-14", "2026-09-30"), 1000)
        self.assertEqual(points("2026-06-15", "2026-09-30"), 750)
        self.assertEqual(points("2026-06-14", "2026-10-01"), 750)
        for date_open in (None, "2026-10-01"):
            with self.assertRaises(HTTPException):
                points(date_open, "2026-09-30")
