"""Read-only statement checks. No database, valuation assumptions or network calls."""

import csv
import heapq
from classification import classify
import io
from collections import Counter
from datetime import datetime, date
from decimal import (
    Decimal as D,
    ROUND_HALF_UP,
    ROUND_HALF_EVEN,
    ROUND_DOWN,
    InvalidOperation,
)
from typing import Literal
from dateutil.relativedelta import relativedelta
from pydantic import BaseModel, Field
from billing import Billing, cap_key, cycle, flexible_on
from cash_replay import replay_cash


class Statement(BaseModel):
    card: str
    purchases: str = Field(min_length=1, max_length=3000000)
    rewards: str = Field(default="", max_length=3000000)
    negative: bool = False
    partial: Literal["review", "proportional", "remaining"] = "review"
    lots: Literal["latest", "earliest"] = "latest"
    freedom_points: bool = False
    adjustment: Literal["review", "posted", "restate"] = "review"
    recorded: D | None = Field(default=None, ge=0, le=10**12, decimal_places=4)
    prior: D = Field(default=D(0), ge=0, le=10000000, decimal_places=2)
    opened: date | None = None
    rounding: Literal["whole", "hundredths", "exact"] = "whole"
    method: Literal["nearest", "even", "truncate"] = "nearest"
    billing: Billing = Billing()


def rows(text):
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff")), strict=True)
    headers = [s.strip().casefold() for s in next(reader, [])]
    if not headers or len(set(headers)) != len(headers):
        raise ValueError(
            "Check the CSV column names for duplicates or missing headers."
        )
    for fields in reader:
        if not fields:
            continue
        if len(fields) != len(headers):
            raise ValueError(f"Wrong column count on line {reader.line_num}.")
        if reader.line_num > 2001:
            raise ValueError("Use at most 2,000 rows per file.")
        yield reader.line_num, dict(zip(headers, (s.strip() for s in fields)))


def pick(row, *names):
    return next((row[n] for n in names if row.get(n)), "")


def number(s, line):
    s = s.replace("$", "").replace(",", "")
    if s.startswith("(") and s.endswith(")"):
        s = "-" + s[1:-1]
    try:
        value = D(s)
        if (
            not value.is_finite()
            or abs(value) > 10**12
            or value.as_tuple().exponent < -4
        ):
            raise InvalidOperation
        return value
    except InvalidOperation:
        raise ValueError(f"Invalid amount or reward on line {line}.") from None


def day(row, line):
    s = pick(row, "post date", "posted date", "transaction date", "date")
    try:
        return datetime.strptime(s, "%Y-%m-%d" if "-" in s else "%m/%d/%Y").date()
    except ValueError:
        raise ValueError(f"Invalid posting date on line {line}.") from None


def identifier(row):
    return pick(row, "transaction id", "id", "reference")


def recorded(row, line, cash):
    if (cash and pick(row, "points", "miles")) or (
        not cash and pick(row, "cash back", "cashback")
    ):
        raise ValueError(
            f"Wrong reward unit on line {line}. Use "
            + ("cash back in dollars." if cash else "points or miles.")
        )
    candidates = [
        row[n]
        for n in (
            "rewards",
            "reward",
            "points",
            "miles",
            "cash back",
            "cashback",
            "recorded",
        )
        if row.get(n)
    ]
    if len(candidates) > 1:
        raise ValueError(
            f"Multiple reward fields on line {line}. Supply one total per row."
        )
    raw = candidates[0] if candidates else ""
    value = number(raw, line) if raw else None
    if cash and value is not None and value != value.quantize(D(".01")):
        raise ValueError(f"Enter cash back in dollars and cents on line {line}.")
    return value


def compare_statement(s, card, Purchase, evaluate):
    if s.freedom_points and s.card != "Chase Freedom Unlimited":
        raise ValueError(
            "Only Freedom Unlimited supports alternate Ultimate Rewards units."
        )
    cash = bool(card.get("cash")) and not s.freedom_points
    bilt = s.card.startswith("Bilt ")
    scale = 100 if cash else 1
    if cash and s.recorded is not None and s.recorded != s.recorded.quantize(D(".01")):
        raise ValueError("Enter the cash back total in dollars and cents.")
    step = (
        D(".01")
        if cash or s.rounding == "hundredths"
        else D(1) if s.rounding == "whole" else D(".0001")
    )

    methods = {
        "nearest": ROUND_HALF_UP,
        "even": ROUND_HALF_EVEN,
        "truncate": ROUND_DOWN,
    }

    def rounded(v):
        return v.quantize(step, rounding=methods[s.method])

    elections = {}
    debits = {}
    raw_rows = []
    refunds = {}
    refund_ids = set()
    skipped = Counter()
    for line, row in rows(s.purchases):
        kind = pick(row, "type", "transaction type").lower()
        debit = pick(row, "bilt cash reversed")
        if debit:
            cents = number(debit, line) * 100
            if cents < 0 or cents != int(cents):
                raise ValueError(
                    f"Enter Bilt Cash Reversed in positive dollars and cents on line {line}."
                )
            debits[line] = int(cents)
        election = pick(row, "bilt cash redeemed")
        if election:
            redeemed = number(election, line) * 100
            if not bilt or redeemed < 0 or redeemed % 3:
                raise ValueError(
                    f"Use Bilt Cash dollars in increments of $0.03 on line {line}."
                )
            elections[line] = int(redeemed)
        original = pick(row, "original transaction id", "original id")
        if original and kind in {"refund", "return", "reversal"}:
            rid = identifier(row)
            if not rid or rid in refund_ids:
                raise ValueError(f"Linked refund needs a unique ID on line {line}.")
            if pick(row, "card") and row["card"].casefold() != s.card.casefold():
                raise ValueError(f"Different card on refund line {line}.")
            refund_ids.add(rid)
            value = abs(
                number(pick(row, "credit", "amount", "transaction amount"), line)
            )
            reversal = recorded(row, line, cash)
            if (
                not value
                or value != value.quantize(D(".01"))
                or (reversal is not None and reversal > 0)
            ):
                raise ValueError(
                    f"Use a nonzero refund amount and negative reward reversal on line {line}."
                )
            refunds.setdefault(original, []).append(
                (day(row, line), line, value, reversal, rid)
            )
            continue
        if kind in {
            "fee",
            "interest",
            "return",
            "refund",
            "payment",
            "credit",
            "transfer",
            "cash advance",
            "adjustment",
            "reversal",
        }:
            skipped[kind] += 1
            continue
        if "debit" in row and not row["debit"]:
            skipped["credit"] += 1
            continue
        amount = number(pick(row, "debit", "amount", "transaction amount"), line)
        if s.negative and "debit" not in row:
            amount = -amount
        if amount <= 0:
            skipped["opposite sign or zero"] += 1
            continue
        if amount > 10000000 or amount != amount.quantize(D(".01")):
            raise ValueError(f"Invalid purchase amount on line {line}.")
        when = day(row, line)
        if s.opened and when < s.opened:
            raise ValueError(f"Purchase predates account opening on line {line}.")
        merchant = pick(row, "merchant", "description", "payee", "name")
        raw = pick(row, "category", "merchant category").casefold()
        code = pick(row, "mcc", "merchant category code")
        category, source = classify(raw, code, merchant)
        warnings = [] if source == "Entered category" else [source]
        if pick(row, "card") and row["card"].casefold() != s.card.casefold():
            raise ValueError(
                f"Different card on line {line}. Use one account per report."
            )
        p = Purchase(
            day=when,
            merchant=merchant,
            category=category,
            amount=amount,
            grocery=s.billing.grocery,
        )
        raw_rows.append((p, line, identifier(row), recorded(row, line, cash), warnings))
    if not 1 <= len(raw_rows) <= 500:
        raise ValueError("Use 1–500 purchases. Check purchase signs.")
    raw_rows.sort(key=lambda item: item[0].day)
    if (raw_rows[-1][0].day - raw_rows[0][0].day).days > 62:
        raise ValueError("Use one statement period at a time.")
    ids = Counter(r[2] for r in raw_rows if r[2])

    if refund_ids.intersection(ids) or refunds.keys() - ids.keys():
        raise ValueError(
            "Each linked refund needs a separate ID and an original purchase in this statement."
        )

    def signature(when, merchant, amount):
        return when, " ".join(merchant.casefold().split()), abs(amount)

    signatures = Counter(signature(p.day, p.merchant, p.amount) for p, *_ in raw_rows)
    linked = {}
    if s.rewards.strip():
        for line, row in rows(s.rewards):
            key = identifier(row)
            if not key:
                merchant = pick(row, "merchant", "description", "payee", "name")
                if not merchant:
                    raise ValueError(
                        f"Rewards line {line} needs a transaction ID or date, merchant and purchase amount."
                    )
                key = signature(
                    day(row, line),
                    merchant,
                    number(pick(row, "amount", "transaction amount", "debit"), line),
                )
                if signatures[key] > 1:
                    raise ValueError(
                        f"Ambiguous match on rewards line {line}. Supply unique IDs."
                    )
            reward = recorded(row, line, cash)
            if key in linked:
                raise ValueError(
                    f"Duplicate match on rewards line {line}. Combine components first."
                )
            if reward is None:
                raise ValueError(f"Missing reward on rewards line {line}.")
            linked[key] = reward
    spent = {}
    pending = []
    housing_rows = []
    housing_returns = Counter()
    separate = D(0)
    components = D(0)
    audit = []
    first = raw_rows[0][0].day
    opened = s.opened or date(first.year, 1, 1)
    if debits.keys() - {
        n
        for p, _, uid, *_ in raw_rows
        if bilt
        and p.category != "Rent"
        and flexible_on(s.billing, opened, cycle(p.day, s.billing.close))
        for _, n, *_ in refunds.get(uid, [])
    }:
        raise ValueError(
            "Bilt Cash Reversed requires a linked flexible everyday return."
        )
    if elections.keys() - {
        line
        for p, line, *_ in raw_rows
        if p.category == "Rent"
        and flexible_on(s.billing, opened, cycle(p.day, s.billing.close))
    }:
        raise ValueError("Enter Bilt Cash Redeemed only on flexible housing purchases.")
    promo = {}
    out = []
    for p, line, uid, observed, warnings in raw_rows:
        if uid and ids[uid] > 1:
            raise ValueError(f"Duplicate transaction ID on purchase line {line}.")
        fingerprint = signature(p.day, p.merchant, p.amount)
        for match in (uid, fingerprint):
            if match not in linked:
                continue
            if observed is not None:
                raise ValueError(f"Rewards supplied twice on purchase line {line}.")
            observed = linked.pop(match)
            if match == fingerprint:
                warnings.append("Matched by unique date, merchant and amount")

        def period(tx):
            if card.get("credit", {}).get("category") == tx.category:
                return (
                    tx.category,
                    tx.day.year
                    - int(tx.day < opened + relativedelta(year=tx.day.year)),
                )
            return cap_key(card, tx, opened)

        while pending and pending[0][:2] <= (p.day, line):
            _, _, bucket, release = heapq.heappop(pending)
            spent[bucket] = max(D(0), spent[bucket] - release)
        key = period(p)
        prior = spent.get(
            key, s.prior if key == period(p.model_copy(update={"day": first})) else D(0)
        )
        tx = p.model_copy(update={"spent": prior})
        r = evaluate(card, tx)
        flex = bilt and flexible_on(s.billing, opened, cycle(p.day, s.billing.close))
        original = p
        gross = r
        separate_delta = D(0)
        if uid in refunds:
            hotel = card.get("credit", {}).get("category") == p.category
            constrained = hotel or r["cap"] is not None
            if constrained and s.adjustment == "review":
                raise ValueError(
                    "Choose a cap and credit refund scenario in Calculation settings."
                )
            total_returned = D(0)
            for posted, refund_line, value, reversal, rid in sorted(refunds[uid]):
                total_returned += value
                if (
                    (posted, refund_line) < (p.day, line)
                    or (posted - first).days > 62
                    or total_returned > original.amount
                ):
                    raise ValueError(
                        f"Check refund dates and amounts for purchase line {line}."
                    )
                if rid in linked:
                    if reversal is not None or linked[rid] > 0:
                        raise ValueError(
                            "Supply one nonpositive reward reversal per refund."
                        )
                    reversal = linked.pop(rid)
                before = r
                p = original.model_copy(
                    update={"amount": original.amount - total_returned}
                )
                r = evaluate(card, p)
                reversed_units = (D(str(before["units"])) - D(str(r["units"]))) / scale
                separate_delta += rounded(reversed_units)
                restored = D(before["credit"] - r["credit"]) / 100
                if constrained and s.adjustment == "posted":
                    # Release only the bonus-eligible slice of a split charge.
                    released = (
                        restored
                        if hotel
                        else min(value, max(D(0), D(gross["cap"]) - prior - p.amount))
                    )
                    heapq.heappush(pending, (posted, refund_line, key, released))
                if bilt and not flex:
                    if original.category != "Rent":
                        housing_rows.append(
                            original.model_copy(
                                update={"day": posted, "amount": -value}
                            )
                        )
                    elif cycle(posted, s.billing.close) != cycle(
                        original.day, s.billing.close
                    ):
                        housing_returns[cycle(original.day, s.billing.close)] += value
                audit.append(
                    dict(
                        original=uid,
                        refund=rid,
                        posted=posted.isoformat(),
                        amount=float(value),
                        reversed=(
                            None
                            if bilt and original.category == "Rent"
                            else float(reversed_units)
                        ),
                        credit_reversed=float(restored),
                        recorded=None if reversal is None else float(reversal),
                    )
                )
                observed = (
                    None
                    if observed is None or reversal is None
                    else observed + reversal
                )
            warnings.append(
                f"Original ${original.amount:.2f} less ${total_returned:.2f} returned. Rounded on net spend at original rate"
            )
            if observed is None:
                warnings.append("Missing purchase or refund rewards. Net row unchecked")
            if constrained:
                warnings.append(
                    "Assumes the last dollars are returned first. Cap or credit restored "
                    + (
                        "at refund posting"
                        if s.adjustment == "posted"
                        else "at original sale"
                    )
                )
            if flex and original.category != "Rent":
                warnings.append(
                    "Entered cash reversal applied to original expiry month."
                )
            elif flex:
                warnings.append(
                    "See Refund details for housing points and original award expirations."
                )
            elif bilt:
                warnings.append(
                    "Housing spend changes in the refund cycle. Rent Day estimates use net original spend."
                )
        usage = gross if s.adjustment == "posted" else r
        if usage["credit"]:
            spent[key] = prior + D(usage["credit"]) / 100
        if usage["cap"] is not None:
            spent[key] = min(
                D(usage["cap"]),
                prior + (original.amount if s.adjustment == "posted" else p.amount),
            )
        if bilt and not flex:
            if original.category == "Rent":
                same = sum(
                    v
                    for dt, _, v, _, _ in refunds.get(uid, [])
                    if cycle(dt, s.billing.close)
                    == cycle(original.day, s.billing.close)
                )
                housing_rows.append(
                    original.model_copy(update={"amount": original.amount - same})
                )
            else:
                housing_rows.append(original)
        if (
            r["credit"]
            or r["cap"]
            or card.get("credit", {}).get("category") == p.category
        ):
            warnings.append(f"Prior eligible usage ${prior:.2f}")
        units = D(str(r["units"]))
        if (
            card["name"].startswith("Bilt ")
            and s.billing.rent_day
            and p.day.day == 1
            and p.category != "Rent"
        ):
            extra = min(units, 1000 - promo.get(p.day, D(0)))
            promo[p.day] = promo.get(p.day, D(0)) + extra
            units += extra
            warnings.append(f"Rent Day bonus {extra}")
        expected = rounded(units / 100 if cash else units)
        base = (p.amount - D(r["credit"]) / 100) * D(card["base"]) / scale
        components += rounded(base) + rounded(units / scale - base)
        separate += (
            rounded(D(str(gross["units"])) / scale) - separate_delta
            if uid in refunds
            else expected
        )
        delta = None if observed is None else observed - expected
        if delta:
            if abs(delta) <= step:
                warnings.append("Check rounding or posting adjustments")
            if (
                rounded(p.amount * D(card["base"]) / (100 if cash else 1)) == observed
                and r["rate"] != r["base"]
            ):
                warnings.append(
                    "Recorded reward matches the base rate. Check category eligibility"
                )
        out.append(
            dict(
                line=line,
                day=p.day.isoformat(),
                merchant=p.merchant,
                amount=float(p.amount),
                category=p.category,
                expected=float(expected),
                observed=None if observed is None else float(observed),
                difference=None if delta is None else float(delta),
                reason=r["reason"],
                notes=warnings,
                credit=r["credit"],
                raw=units / 100 if cash else units,
            )
        )
    housing = D(0)
    cash_report = None
    restored_cash = expired = 0
    if bilt and (s.billing.flexible or any(p.category == "Rent" for p, *_ in raw_rows)):
        from billing import housing as compute_housing
        from ortools.sat.python import cp_model

        s.billing.check_opening(first)
        cash_report = replay_cash(
            s, opened, raw_rows, refunds, audit, elections, debits
        )
        if cash_report:
            restored_cash = cash_report["restored"]
            expired = cash_report["expired"]
            housing = D(cash_report["points"])
        model = cp_model.CpModel()
        cycles = compute_housing(
            model,
            sorted(housing_rows, key=lambda p: p.day),
            [1] * len(housing_rows),
            s.billing.model_copy(update={"cash": 0, "awards": []}),
            opened,
            100,
        )
        solver = cp_model.CpSolver()
        if solver.solve(model) != cp_model.OPTIMAL:
            raise ValueError("Unable to calculate housing rewards.")
        housing += D(sum(solver.value(c["points"]) for c in cycles))
        for end, value in housing_returns.items():
            ledger = next(c for c in cycles if c["end"] == end.isoformat())
            rent = solver.value(ledger["rent"])
            spend = solver.value(ledger["spend"])
            tier = sum(4 * spend >= k * rent for k in range(1, 5))
            if not tier or rent * (tier + 1) < 250 * 400:
                raise ValueError(
                    "A prior housing award at the minimum floor needs manual review."
                )
            housing -= min(
                solver.value(ledger["points"]), rounded(value * (tier + 1) / 4)
            )
        housing = max(D(0), housing)
        for r in out:
            if r["category"] == "Rent":
                r["notes"].append(
                    "Compared at cycle level only. Include housing in the statement total."
                )
                r["difference"] = None
    comparable = [r for r in out if r["difference"] is not None]
    raw = [r.pop("raw") for r in out]
    groups = Counter()
    for row, value in zip(out, raw):
        groups[row["category"]] += value
    aggregate = rounded(sum(raw)) + housing
    scenarios = []
    for method, mode in methods.items():
        for scope, values in (
            ("purchase", raw),
            ("category", groups.values()),
            ("period", [sum(raw)]),
        ):
            total = sum(v.quantize(step, rounding=mode) for v in values) + housing
            scenarios.append(
                dict(
                    matched=(
                        sum(
                            v.quantize(step, rounding=mode) == D(str(row["observed"]))
                            for row, v in zip(out, raw)
                            if row["difference"] is not None
                        )
                        if scope == "purchase"
                        else None
                    ),
                    method=method,
                    scope=scope,
                    total=float(total),
                    difference=(
                        None if s.recorded is None else float(s.recorded - total)
                    ),
                )
            )
    expected = sum(D(str(r["expected"])) for r in out) + housing
    observed = sum(D(str(r["observed"])) for r in comparable)
    checked = sum(D(str(r["expected"])) for r in comparable)
    matched = sum(r["difference"] == 0 for r in comparable)
    return dict(
        rounding_status="Estimate only. Issuer posting precision, rounding stage and tie handling are unverified.",
        adjustments=audit,
        adjustment=s.adjustment,
        separate=None if bilt else float(separate + housing),
        components=float(components + housing),
        unit=(
            "Ultimate Rewards points"
            if s.freedom_points
            else card.get("rewardLabel", "USD" if cash else "points / miles")
        ),
        rows=out,
        skipped=dict(skipped),
        unlinked=len(linked),
        matched=matched,
        checked=len(comparable),
        observed=float(observed),
        comparable=float(checked),
        total=float(expected),
        aggregate=float(aggregate),
        scenarios=scenarios,
        method=s.method,
        step=str(step),
        refunds=len(refund_ids),
        cash_replay=cash_report,
        restored_cash=restored_cash,
        expired=expired,
        housing=float(housing),
        difference=None if s.recorded is None else float(s.recorded - expected),
        recorded=float(s.recorded) if s.recorded is not None else None,
        credits=sum(r["credit"] for r in out),
    )
