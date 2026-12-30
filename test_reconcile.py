import json
import unittest
from fastapi import HTTPException
from app import reconcile, Statement


class ReconciliationTests(unittest.TestCase):
    def report(self, text, card="Chase Sapphire Preferred", **kwargs):
        response = reconcile(Statement(card=card, purchases=text, **kwargs))
        self.assertEqual(response.headers["cache-control"], "no-store")
        return json.loads(response.body)

    def test_bilt_issuer_example(self):
        # https://support.biltrewards.com/hc/en-us/articles/42897766682381-Bilt-Card-2-0-Program-Overview
        # Published March 28–April 27 example. Aggregate everyday spend entered on a non-promotion day.
        r = self.report(
            "Date,Category,Amount\n2026-04-05,Rent,2000\n2026-04-09,Other,1500",
            "Bilt Blue",
            billing={"close": 27},
        )
        self.assertEqual(r["housing"], 2000)
        self.assertIsNone(r["difference"])
        self.assertEqual(r["checked"], 0)

    def test_recorded_zero_is_evidence(self):
        r = self.report(
            "Date,Amount,MCC,Points\n2026-12-03,10,5812,0\n2026-12-04,20,5812,"
        )
        self.assertEqual(r["checked"], 1)
        self.assertEqual(r["rows"][0]["difference"], -30)
        self.assertIsNone(r["rows"][1]["difference"])

    def test_separate_id_and_conflicting_category(self):
        r = self.report(
            "Post Date,Amount,Transaction ID,MCC,Category\n12/05/2026,-15,X,5411,Dining\n12/04/2026,-20,Y,5812,",
            rewards="ID,Rewards\nX,15\nZ,500\nY,60",
            negative=True,
        )
        self.assertEqual((r["matched"], r["checked"], r["unlinked"]), (1, 2, 1))
        self.assertIn("MCC suggests", r["rows"][1]["notes"][0])
        self.assertEqual(r["observed"], 75)

    def test_do_not_double_count(self):
        for rewards in ["ID,Points\na,1\na,2", "ID,Points\na,55", "ID,Cash Back\na,2"]:
            with self.assertRaises(HTTPException):
                self.report(
                    "Date,Amount,ID,Points\n2026-12-05,10,a,55", rewards=rewards
                )

    def test_cash_units_and_rounding(self):
        r = self.report(
            "Date,Debit,Cash Back\n2026-12-02,1,0.02\n2026-12-03,1,0.02",
            "Capital One Quicksilver",
            recorded="0.03",
        )
        self.assertEqual(
            (r["total"], r["aggregate"], r["difference"]), (0.04, 0.03, -0.01)
        )
        self.assertEqual(r["matched"], 2)

    def test_prior_cap_and_reset(self):
        r = self.report(
            "Date,Amount,Category\n2026-09-30,50,Gas\n2026-10-01,50,Gas",
            "U.S. Bank Altitude Connect",
            prior=975,
        )
        self.assertEqual([row["expected"] for row in r["rows"]], [125, 200])

    def test_credits_and_refunds(self):
        r = self.report(
            "Date,Amount,Category,Type,Rewards\n2026-12-02,-110,Chase hotel,Sale,50\n2026-12-03,10,Chase hotel,Return,-50",
            negative=True,
        )
        self.assertEqual(r["total"], 50)
        self.assertEqual(r["credits"], 10000)
        self.assertEqual(r["skipped"], {"return": 1})

    def test_all_catalog_cards(self):
        from app import cards

        for card in cards:
            with self.subTest(card=card["name"]):
                report = self.report(
                    "Date,Amount,Category\n2026-12-02,100,Other", card["name"]
                )
                self.assertAlmostEqual(
                    report["total"],
                    float(card["base"]) * (1 if card.get("cash") else 100),
                )

    def test_no_id(self):
        text = 'Date,Description,Amount,Category\n2026-05-08,"Cafe, Inc",5,Dining\n'
        rewards = 'Date,Merchant,Amount,Points\n05/08/2026,"CAFE, INC",-5,15'
        self.assertEqual(self.report(text, rewards=rewards)["matched"], 1)
        with self.assertRaises(HTTPException):
            self.report(text + text.splitlines()[-1], rewards=rewards)
