"""Publish only public rates for eligible purchases. No account or wallet data."""

import json
from pathlib import Path
from app import cards, evaluate, Purchase


def export():
    output = []
    for card in cards:
        rates = {}
        for category in [
            "Dining",
            "Groceries",
            "Gas",
            "Travel",
            "Drugstores",
            "Streaming",
            "Entertainment",
            "Other",
        ]:
            row = evaluate(
                card, Purchase(day="2026-12-29", category=category, amount=100)
            )
            rates[category] = dict(rate=row["rate"], cap=row["cap"])
        output.append(
            dict(
                name=card["name"],
                base=float(card["base"]),
                fee=float(card["fee"]),
                cpp=row["cpp"],
                cash=row["cash"],
                rewardLabel=row["rewardLabel"],
                rates=rates,
            )
        )
    Path("pages-dist/examples.json").write_text(json.dumps(output))


if __name__ == "__main__":
    export()
