"""Synthetic posting-order and precision cases, independent of private data."""

from unittest import TestCase
from fastapi import HTTPException
from test_evidence import check

USB = "U.S. Bank Altitude Connect"
FREEDOM = "Chase Freedom Unlimited"
BLUE = "Bilt Blue"
HEADER = "Date,ID,Type,Original ID,Category,Amount\n"


class Adjustments(TestCase):
    def test_cap_between_and_after(self):
        text = HEADER + """2026-12-02,a,Sale,,Gas,100
2026-12-03,b,Sale,,Gas,50
2026-12-04,r,Refund,a,,-80
2026-12-05,c,Sale,,Gas,50"""
        with self.assertRaises(HTTPException):
            check(text, USB, prior=950)
        posted = check(text, USB, prior=950, adjustment="posted")
        self.assertEqual([row["expected"] for row in posted["rows"]], [80, 50, 140])
        self.assertEqual(posted["adjustments"][0]["reversed"], 170)
        self.assertEqual(
            [
                row["expected"]
                for row in check(text, USB, prior=950, adjustment="restate")["rows"]
            ],
            [80, 140, 50],
        )
        # The earlier purchase can only release the original quarter's allowance.
        reset = (
            text.replace("12-02", "09-30")
            .replace("12-03", "10-01")
            .replace("12-04", "10-02")
            .replace("12-05", "10-03")
            .replace("Gas,50", "Gas,1000")
        )
        self.assertEqual(
            check(reset, USB, prior=950, adjustment="posted")["rows"][-1]["expected"],
            1000,
        )

    def test_hotel_credit_and_two_returns(self):
        text = HEADER + """2026-12-02,a,Sale,,Chase hotel,150
2026-12-03,b,Sale,,Chase hotel,60
2026-12-04,r,Refund,a,,-40
2026-12-05,s,Refund,a,,-50
2026-12-06,c,Sale,,Chase hotel,40"""
        r = check(text, adjustment="posted")
        self.assertEqual([v["credit_reversed"] for v in r["adjustments"]], [0, 40])
        self.assertEqual([v["credit"] for v in r["rows"]], [6000, 0, 4000])
        self.assertEqual(
            [v["credit"] for v in check(text, adjustment="restate")["rows"]],
            [6000, 4000, 0],
        )

    def test_bilt_spend_posting(self):
        # Each cycle has $1,000 housing and $750 everyday before a $300 return.
        rows = HEADER + """2026-10-03,a,Sale,,Rent,1000
2026-10-04,b,Sale,,Other,750
2026-11-03,c,Sale,,Rent,1000
2026-11-04,d,Sale,,Other,750
2026-11-05,r,Refund,b,,-300"""
        r = check(rows, BLUE)
        self.assertEqual(r["housing"], 1500)
        self.assertEqual(r["total"], 2700)
        # Different tier in first cycle distinguishes posting from retroactive restatement.
        rows = rows.replace("b,Sale,,Other,750", "b,Sale,,Other,1000")
        self.assertEqual(check(rows, BLUE)["housing"], 1750)
        self.assertEqual(check(rows.replace("11-05", "10-05"), BLUE)["housing"], 1750)
        with self.assertRaises(HTTPException):
            check(rows, BLUE, billing={"flexible": True})

    def test_housing_return(self):
        rows = HEADER + """2026-10-03,a,Sale,,Rent,1000
2026-10-04,b,Sale,,Other,500
2026-11-05,r,Refund,a,,-200"""
        self.assertEqual(check(rows, BLUE)["housing"], 600)
        self.assertEqual(check(rows.replace("11-05", "10-05"), BLUE)["housing"], 600)
        self.assertEqual(
            check(rows.replace("11-05", "10-05").replace("-200", "-1000"), BLUE)[
                "housing"
            ],
            0,
        )
        with self.assertRaises(HTTPException):
            check(rows.replace("Other,500", "Other,100"), BLUE)

    def test_freedom(self):
        csv = (
            "Date,Amount,Category,Points\n2026-12-01,1,Dining,3\n2026-12-02,3,Other,4.5"
        )
        r = check(csv, FREEDOM, freedom_points=True)
        self.assertEqual((r["components"], r["total"]), (9, 8))
        self.assertEqual(r["scenarios"][0]["matched"], 1)
        precise = check(csv, FREEDOM, freedom_points=True, rounding="hundredths")
        self.assertEqual((precise["total"], precise["matched"]), (7.5, 2))
        with self.assertRaises(HTTPException):
            check(csv, USB, freedom_points=True)
        with self.assertRaises(HTTPException):
            check(csv, FREEDOM)

    def test_separate_rounding(self):
        text = HEADER + """2026-12-02,a,Sale,,Other,2
2026-12-03,b,Refund,a,,-1"""
        r = check(text, FREEDOM)
        self.assertEqual((r["total"], r["separate"]), (0.02, 0.01))

    def test_flexible_reversal_timing(self):
        rows = HEADER + """2026-10-03,a,Sale,,Rent,1000
2026-10-04,b,Sale,,Rent,1000
2026-10-05,r,Refund,a,,-1000
2026-10-05,c,Sale,,Rent,500"""
        data = check(rows, BLUE, billing={"flexible": True, "cash": 3001})
        self.assertEqual((data["housing"], data["restored_cash"]), (500, 3000))
        self.assertEqual(
            check(
                rows.replace("10-05,r", "10-06,r"),
                BLUE,
                billing={"flexible": True, "cash": 3001},
            )["housing"],
            0,
        )
        with self.assertRaises(HTTPException):
            check(
                rows.replace("-1000", "-900"),
                BLUE,
                billing={"flexible": True, "cash": 3001},
            )
