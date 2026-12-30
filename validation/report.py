"""Run from the project root with python -m validation.report [--live]."""

from pathlib import Path
import csv, io, unittest, json, sys
from decimal import Decimal
from .reference import cards, CAP, REI, CASH, TIER, USB, BILT
from test_public_examples import purchase, report


def evidence(ref):
    if ref.source == BILT:
        return "Bilt housing examples"
    if ref.source == REI:
        return "REI calculator"
    if ref.source == USB:
        return "Bank calculator"
    if ref.name.startswith("Capital One Quicksilver"):
        return "1.5% illustration"
    if ref.name.startswith("Capital One Savor"):
        return "3% illustration"
    if ref.name == "Chase Sapphire Preferred":
        return "Hyatt transfer example"
    return "Published rates"


def main(live):
    suite = unittest.defaultTestLoader.discover(".")
    result = unittest.TextTestRunner().run(suite)
    if not result.wasSuccessful():
        raise SystemExit(1)
    directory = Path(__file__).parent
    body = (directory / "notes.md").read_text()
    output = io.StringIO()
    table = csv.writer(output)
    table.writerow(
        [
            "Card",
            "Issuer source",
            "Evidence",
            "Category",
            "USD spent",
            "Unit",
            "Expected",
            "CardIQ",
            "Difference",
        ]
    )
    if live:
        import httpx

        client = httpx.Client(
            base_url="http://127.0.0.1:8134", trust_env=False, timeout=15
        )
    count = 0
    for ref in cards:
        for category, target in ref.expected.items():
            if live:
                resp = client.post(
                    "/api/reconcile",
                    json={
                        "card": ref.name,
                        "purchases": f"Date,Category,Amount\n2026-10-12,{category},100",
                    },
                )
                resp.raise_for_status()
                data = resp.json()
            else:
                data = report(ref.name, [purchase(category)])
            actual = data["total"]
            if actual != target or data["checked"] or data["recorded"] is not None:
                raise RuntimeError(
                    f"{ref.name} {category} expected {target}, got {actual}"
                )
            table.writerow(
                [
                    ref.name,
                    ref.source,
                    "Rate-derived",
                    category,
                    100,
                    ref.unit,
                    target,
                    actual,
                    Decimal(str(actual)) - Decimal(str(target)),
                ]
            )
            count += 1
        award = "—"
        if ref.offer:
            threshold, payout = ref.offer
            award = f"${threshold:,} → {payout:,} {ref.unit}"
        body += f"| [{ref.name}]({ref.source}) | {evidence(ref)} | {len(ref.expected)} | {award} |\n"
    if live:
        client.close()
    body = (
        body.replace("{tests}", str(result.testsRun))
        .replace("{cases}", str(count))
        .replace(
            "{path}", "running local HTTP endpoint" if live else "in-process endpoint"
        )
    )
    (directory / "results.csv").write_text(output.getvalue())
    (directory / "REPORT.md").write_text(body)
    print(f"All {count} rate cases passed for {len(cards)} cards.")


if __name__ == "__main__":
    main("--live" in sys.argv)
