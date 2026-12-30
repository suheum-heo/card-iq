from unittest import TestCase
from fastapi import HTTPException
from test_evidence import check

HEADER = "Date,ID,Type,Original ID,Category,Amount,Bilt Cash Redeemed\n"
SALE = "2027-02-27,a,Sale,,Rent,1000,"
REFUND = "2027-03-01,r,Refund,a,,-1000,"


def run(*lines, **kw):
    billing = kw.pop(
        "billing",
        dict(
            flexible=True,
            legacy=True,
            awards=[
                dict(earned="2026-02-07", cents=1200),
                dict(earned="2026-10-10", cents=1800),
            ],
        ),
    )
    return check(
        HEADER + "\n".join(lines),
        "Bilt Blue",
        billing=billing,
        opened=kw.pop("opened", "2026-01-10"),
        **kw,
    )


class CashReplay(TestCase):
    def test_expired_forfeited_once(self):
        r = run(SALE, REFUND, "2027-03-01,b,Sale,,Rent,1000,")
        c = r["cash_replay"]
        self.assertEqual(
            (
                r["housing"],
                r["expired"],
                c["forfeited"],
                c["balance"],
                r["restored_cash"],
            ),
            (600, 0, 1200, 0, 1800),
        )
        self.assertEqual(r["adjustments"][0]["reversed"], 1000)

    def test_last_day_restoration(self):
        refund = REFUND.replace("03-01", "02-28")
        r = run(SALE, refund)
        self.assertEqual(
            (r["expired"], r["restored_cash"], r["cash_replay"]["balance"]),
            (1200, 3000, 1800),
        )
        r = run(SALE, refund, "2027-02-28,b,Sale,,Rent,1000,")
        self.assertEqual((r["housing"], r["expired"]), (1000, 0))

    def test_partial_order(self):
        for order, restored in [("latest", 1500), ("earliest", 300)]:
            r = run(
                SALE,
                REFUND.replace("-1000", "-500"),
                partial="proportional",
                lots=order,
            )
            self.assertEqual((r["housing"], r["restored_cash"]), (500, restored))
            self.assertEqual(r["cash_replay"]["forfeited"], 1500 - restored)

    def test_election_and_split(self):
        half = REFUND.replace("-1000", "-500")
        for method, expected in [("remaining", 500), ("proportional", 250)]:
            r = run(SALE + "15", half, partial=method)
            self.assertEqual(r["housing"], expected)
            r = run(SALE + "15", half, half.replace(",r,", ",s,"), partial=method)
            self.assertEqual(
                (r["housing"], r["restored_cash"], r["cash_replay"]["forfeited"]),
                (0, 300, 1200),
            )
        for value in ["30.03", "1.01", "-3"]:
            with self.assertRaises(HTTPException):
                run(SALE + value)
        self.assertEqual(run(SALE + "0")["housing"], 0)

    def test_cross_option_change(self):
        r = run(
            SALE,
            REFUND,
            "2027-03-02,b,Sale,,Rent,1000,",
            billing=dict(flexible=True, cash=3000),
            opened="2026-03-10",
        )
        self.assertEqual((r["restored_cash"], r["housing"]), (3000, 250))

    def test_drift_and_conservation(self):
        for n in [1, 2, 7, 19, 101, 999]:
            r = run(
                SALE + f"{n*.03:.2f}",
                *[
                    REFUND.replace(",r,", f",r{i},").replace("-1000", v)
                    for i, v in enumerate(["-333.33", "-333.33", "-333.34"])
                ],
                partial="proportional",
            )
            c = r["cash_replay"]
            self.assertEqual(sum(a["reversed"] for a in r["adjustments"]), n)
            self.assertEqual(c["balance"] + c["expired"] + c["forfeited"], 3000)

    def test_entered_cash_adjustment(self):
        csv = (
            HEADER.strip()
            + ",Bilt Cash Reversed\n2026-10-01,a,Sale,,Other,100,,\n2026-10-02,b,Refund,a,,-25,,"
        )
        b = {"flexible": True}
        r = check(csv + "1", "Bilt Blue", billing=b)
        self.assertEqual(r["cash_replay"]["balance"], 300)
        for invalid in ["", "-1", "1.001", "4.01"]:
            with self.assertRaises(HTTPException):
                check(csv + invalid, "Bilt Blue", billing=b)
