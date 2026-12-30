"""Deterministic synthetic checks, independent of personal spending."""

import itertools, random, unittest
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
from app import Purchase, cards_by_name, simulate, evaluate
from planning import optimize
from validation.reference import cards


def money(n):
    return int(n.quantize(D(1), rounding=ROUND_HALF_UP))


def independent_sum(ref, txs, cpp):
    # Native rewards expressed as earnings for a $100 spend in the reference.
    cash = ref.unit in ("USD", "REI reward dollars")
    total = 0
    spend = {}
    for p in txs:
        amount = p.amount
        per_dollar = D(str(ref.expected[p.category])) / (1 if cash else 100)
        base = D(str(ref.expected["Other"])) / (1 if cash else 100)
        eligible = amount
        key = None
        if ref.name == "U.S. Bank Altitude Connect" and p.category == "Gas":
            limit = 1000
            key = (p.day.month - 1) // 3
        if p.category in ["Groceries", "Dining"] and ref.name in (
            "Marriott Bonvoy Bountiful",
            "Southwest Rapid Rewards Premier",
        ):
            limit = 15000 if ref.name.startswith("Marriott") else 8000
            key = "food"
        if key is not None:
            eligible = min(amount, max(0, limit - spend.get(key, 0)))
            spend[key] = spend.get(key, 0) + amount
        if p.category == "Chase hotel" and ref.name == "Chase Sapphire Preferred":
            credit = min(amount, max(0, 100 - spend.get("hotel", 0)))
            spend["hotel"] = spend.get("hotel", 0) + credit
            total += int(100 * credit)
            eligible = amount = amount - credit
            per_dollar = D(5)
        if (
            p.category == "Gas"
            and ref.name == "Chase Sapphire Preferred"
            and p.day < date(2026, 6, 15)
        ):
            per_dollar = D(1)
        total += money(
            (eligible * per_dollar + (amount - eligible) * base) * (1 if cash else cpp)
        )
    return total


class CrossChecks(unittest.TestCase):
    def test_mixed_spend(self):
        rng = random.Random(8134)
        for ref in cards:
            name = ref.name
            card = cards_by_name[name]
            for cpp in [D("0.53"), D("1.00"), D("2.03")]:
                with self.subTest(card=name, cpp=cpp):
                    rows = [
                        Purchase(
                            amount=D(rng.randint(1, 150000)) / 100,
                            category=rng.choice(list(ref.expected)),
                            day=date(2026, m, day),
                            valuations={name: cpp},
                        )
                        for m in range(1, 13)
                        for day in [3, 11, 19, 27]
                    ]
                    expected = independent_sum(ref, rows, cpp)
                    actual = simulate(rows, [name])[1]["net"]
                    self.assertEqual(expected, actual)
                    result = optimize([card], rows, 1, False, {name: cpp}, evaluate, {})
                    self.assertTrue(result["optimal"])
                    self.assertEqual(result["net"], expected - 100 * ref.fee)

    def test_six_purchase_portfolios(self):
        rng = random.Random(721)
        groups = [(0, 1, 2), (2, 11, 24), (20, 24, 11), (4, 6, 7)]
        for group in groups:
            refs = [cards[i] for i in group]
            # Include all three cards' categories, with base rates for unmodeled categories.
            choices = sorted(set.union(*(set(c.expected) for c in refs)))
            for i in range(4):
                with self.subTest(group=group, sequence=i):
                    rows = [
                        Purchase(
                            day=date(2026, 9, d + 2),
                            category=rng.choice(choices),
                            amount=D(rng.randint(100, 500000)) / 100,
                        )
                        for d in range(6)
                    ]

                    def score(assignment):
                        total = 0
                        for j, ref in enumerate(refs):
                            transactions = [
                                (
                                    p
                                    if p.category in ref.expected
                                    else p.model_copy(update={"category": "Other"})
                                )
                                for p, k in zip(rows, assignment)
                                if k == j
                            ]
                            if transactions:
                                total += (
                                    independent_sum(ref, transactions, D(1))
                                    - ref.fee * 100
                                )
                        return total

                    expected = max(
                        score(ids)
                        for ids in itertools.product(range(3), repeat=6)
                        if len(set(ids)) <= 2
                    )
                    names = [c.name for c in refs]
                    result = optimize(
                        [cards_by_name[n] for n in names],
                        rows,
                        2,
                        False,
                        dict.fromkeys(names, D(1)),
                        evaluate,
                        {},
                    )
                    self.assertTrue(result["optimal"])
                    self.assertEqual(result["net"], expected)
                    self.assertEqual(
                        score([names.index(n) for n in result["allocation"]]), expected
                    )
