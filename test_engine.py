import unittest
from app import Purchase, compare, simulate


def original_wallet(p):
    return [r for r in compare(p) if r["name"] in {c["name"] for c in cards[:4]}]


class EngineTests(unittest.TestCase):
    def purchase(self, **kwargs):
        return Purchase(
            **({"amount": 150, "category": "Dining", "day": "2026-01-01"} | kwargs)
        )

    def test_preview(self):
        self.assertEqual(
            [r["net"] for r in original_wallet(self.purchase())], [900, 450, 300, 225]
        )

    def test_partial_cap(self):
        row = evaluate(cards[2], self.purchase(category="Gas", spent=900))
        self.assertEqual(row["net"], 450)
        self.assertTrue(row["split"])

    def test_exclusion(self):
        rows = original_wallet(self.purchase(category="Groceries", merchant=" TARGET "))
        self.assertEqual(max(r["net"] for r in rows), 300)

    def test_foreign(self):
        self.assertEqual(original_wallet(self.purchase(foreign=True))[-1]["net"], 0)

    def test_reset_and_sort(self):
        history = [
            self.purchase(category="Gas", amount=1000, day=d)
            for d in ["2027-01-01", "2026-03-01", "2026-01-01"]
        ]
        self.assertEqual(simulate(history)[3]["net"], 9000)

    def test_override(self):
        self.assertTrue(
            original_wallet(
                self.purchase(valuations={"Chase Sapphire Preferred": 0.5})
            )[0]["cash"]
        )


from app import Plan, plan, cards, travel, Trip, evaluate
from itertools import product
from decimal import Decimal


class PlannerTests(unittest.TestCase):
    def test_mcc(self):
        self.assertEqual(
            Purchase(day="2026-01-01", amount=1, mcc="5812").category, "Dining"
        )

    def test_transfer(self):
        best = travel(Trip(card=cards[0]["name"], points=1000))
        self.assertEqual(
            next(r["points"] for r in best if r["path"][-1] == "World of Hyatt"), 750
        )
        from fastapi import HTTPException

        with self.assertRaises(HTTPException):
            travel(Trip(card="Bilt Blue", points=1000))
        self.assertEqual(
            len(travel(Trip(card="Bilt Blue", points=1000, elite=True))), 7
        )

    def test_expiry(self):
        name = cards[0]["name"]
        rows = [
            Purchase(day=f"2026-0{m}-01", category="Chase hotel", amount=150)
            for m in [5, 6, 7]
        ]
        result = plan(Plan(cards=[name], history=rows, opened={name: "2025-06-01"}))
        self.assertEqual(result["cards"][0]["credit"], 15000)
        self.assertEqual(result["net"], 15000 + 3000 - 9500)
        self.assertEqual(simulate(rows)[1]["net"], 10000 + 3500)

    def test_open(self):
        name = cards[0]["name"]
        p = Purchase(day="2026-02-01", amount=5000, opened={name: "2026-02-02"})
        self.assertNotIn(name, [r["name"] for r in compare(p)])
        for day, bonus in [("05-01", 150000), ("05-02", 0)]:
            row = Purchase(day="2026-" + day, amount=5000)
            self.assertEqual(
                plan(Plan(cards=[name], opened=p.opened, history=[row], new=True))[
                    "cards"
                ][0]["bonus"],
                bonus,
            )

    def test_import(self):
        from imports import preview, ImportFile

        r = preview(
            ImportFile(
                text='Transaction Date,Description,Category,Type,Amount\n12/02/2026,"A, B",Food & Drink,Sale,-5.20\n12/03/2026,C,Other,Return,1'
            )
        )
        self.assertEqual(r["rows"], ["2026-12-02,5.20,Dining,US,A B"])
        self.assertEqual(r["skipped"], 1)
        self.assertEqual(
            preview(
                ImportFile(text="Date,Debit,Credit\n2026-12-02,10,\n2026-12-03,,10")
            )["skipped"],
            1,
        )

    def test_bonus_window(self):
        for day, expected in [("03-31", 20000), ("04-01", 0)]:
            rows = [Purchase(day="2026-" + day, amount=500)]
            result = plan(Plan(cards=[cards[1]["name"]], history=rows, new=True))
            self.assertEqual(result["cards"][0]["bonus"], expected)

    def test_exhaustive(self):
        rows = [
            Purchase(day="2026-01-01", amount=a, category=c, foreign=f)
            for a, c, f in [
                (900, "Gas", False),
                ("800.55", "Gas", True),
                (4000, "Dining", False),
                (1000, "Travel", True),
            ]
        ]

        def score(ids):
            spent = Decimal(0)
            net = -sum(cards[i]["annual"] * 100 for i in set(ids))
            for i, p in zip(ids, rows):
                r = evaluate(cards[i], p.model_copy(update={"spent": spent}))
                net += r["net"]
                if r["cap"]:
                    spent += p.amount
            return net

        expected = max(
            score(ids)
            for ids in product(range(4), repeat=len(rows))
            if len(set(ids)) <= 2
        )
        names = [c["name"] for c in cards[:4]]
        result = plan(Plan(cards=names, history=rows, limit=2))
        self.assertEqual(result["net"], expected)
        self.assertEqual(
            score([names.index(n) for n in result["allocation"]]), expected
        )


from billing import Billing, Offer
from app import insights
from monitor import signals


class Extended(unittest.TestCase):
    def test_sources(self):
        self.assertEqual(len(set(c["name"] for c in cards)), 30)
        for c in cards:
            self.assertTrue(c["source"].startswith("https://"))
            self.assertTrue(c["reviewed"])
        self.assertNotEqual(signals("<b>$95</b>"), signals("<b>$99</b>"))

    def test_history(self):
        for day, rate in [("2026-06-14", 1), ("2026-06-15", 3)]:
            self.assertEqual(
                evaluate(cards[0], Purchase(day=day, category="Gas", amount=100))[
                    "rate"
                ],
                rate,
            )
        name = cards[0]["name"]
        for day, bonus in [("2026-06-15", 200000), ("2026-12-29", 150000)]:
            r = plan(
                Plan(
                    cards=[name],
                    opened={name: day},
                    new=True,
                    history=[Purchase(day=day, amount=5000)],
                )
            )
            self.assertEqual(r["cards"][0]["bonus"], bonus)
        for y, rate in [(2026, 3), (2027, 2)]:
            self.assertEqual(
                evaluate(
                    cards[-1], Purchase(day=f"{y}-12-31", category="Dining", amount=20)
                )["rate"],
                rate,
            )

    def bilt(self, amount, options, day="2026-01-09", housing=2000):
        rows = [
            Purchase(day=day, amount=amount, category="Dining"),
            Purchase(day="2026-01-10", amount=housing, category="Rent"),
        ]
        return plan(Plan(history=rows, cards=["Bilt Blue"], billing=options))["cards"][
            0
        ]["cycles"]

    def test_tiers(self):
        for amount, points in [
            (499, 250),
            (500, 1000),
            (1000, 1500),
            (1500, 2000),
            (2000, 2500),
        ]:
            self.assertEqual(self.bilt(amount, Billing())[0]["points"], points)
        self.assertEqual(self.bilt(2000, Billing(close=9))[1]["points"], 250)

    def test_flexible(self):
        cycle = self.bilt(1000, Billing(flexible=True))[0]
        self.assertEqual((cycle["points"], cycle["balance"]), (1333, 1))
        cycle = self.bilt(1000, Billing(flexible=True, cash=300), "2026-01-12")[0]
        self.assertEqual((cycle["points"], cycle["balance"]), (100, 4000))

    def test_shared_cap(self):
        n = "Southwest Rapid Rewards Premier"
        rows = [
            Purchase(day="2026-05-15", category=c, amount=5000)
            for c in ["Dining", "Groceries"]
        ]
        self.assertEqual(simulate(rows, [n])[1]["net"], 21600)
        self.assertEqual(
            plan(Plan(cards=[n], history=rows))["cards"][0]["rewards"], 21600
        )

    def test_actual(self):
        name = cards[1]["name"]
        s = Plan(
            cards=[name, cards[2]["name"]],
            history=[
                Purchase(day="2026-04-01", amount=100, category="Travel", actual=name)
            ],
        )
        r = insights(s)
        self.assertEqual(r["current"]["net"] - r["actual"]["net"], 250)
        s.offers = [
            Offer(
                card=name,
                kind="retention",
                start="2026-04-01",
                end="2026-04-30",
                threshold=10000,
                reward=500,
            )
        ]
        r = insights(s)
        self.assertEqual(r["actual"]["net"], 650)
        self.assertEqual(r["current"]["net"], 650)

    def test_rent_day(self):
        rows = [
            Purchase(day="2026-03-01", amount=300, category="Dining") for _ in range(2)
        ]
        r = plan(Plan(cards=["Bilt Obsidian"], history=rows))
        self.assertEqual(r["cards"][0]["rent_day"], 1500)
        self.assertEqual(r["cards"][0]["rewards"], 2700)

    def test_bilt_only(self):
        rows = [Purchase(day="2026-03-02", category="Rent", amount=1000)]
        r = plan(
            Plan(
                cards=["Bilt Blue", cards[1]["name"]],
                billing=Billing(bilt_only=True),
                history=rows,
            )
        )
        self.assertEqual(r["allocation"], ["Bilt Blue"])
        self.assertEqual(r["net"], 375)

    def test_recommend(self):
        s = Plan(
            cards=[cards[0]["name"], cards[1]["name"]],
            history=[Purchase(day="2026-09-04", category="Travel", amount=300)],
        )
        r = insights(s)
        self.assertEqual(r["drop"]["name"], cards[0]["name"])
        self.assertIsNone(r["actual"])
        s.cards = [cards[1]["name"]]
        self.assertGreater(insights(s)["add"]["delta"], 0)
