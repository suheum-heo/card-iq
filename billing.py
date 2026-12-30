"""Integer billing-cycle constraints shared by replay and planning."""

from datetime import date
from dateutil.relativedelta import relativedelta
from decimal import Decimal
from pydantic import BaseModel, Field, model_validator
from typing import Literal


def expires(earned):
    return earned + relativedelta(years=1, day=31)


class CashAward(BaseModel):
    earned: date = Field(le=date(9998, 12, 31))
    cents: int = Field(gt=0, le=10000000)


class Billing(BaseModel):
    awards: list[CashAward] = Field(default=[], max_length=100)

    def check_opening(self, first):
        if self.flexible and any(a.earned > first for a in self.awards):
            raise ValueError(
                "Opening Bilt Cash must be earned by the first purchase date."
            )

    close: int = Field(default=31, ge=1, le=31)
    rent_day: bool = True
    bilt_only: bool = False
    flexible: bool = False
    legacy: bool = False
    cash: int = Field(
        default=0, ge=0, le=10000000
    )  # cents available before the first row
    grocery: bool = False


class Offer(BaseModel):
    card: str
    kind: Literal["spend", "retention"]
    start: date
    end: date
    threshold: int = Field(ge=0, le=1000000000)
    reward: int = Field(gt=0, le=100000000)
    category: str = ""
    merchant: str = ""

    @model_validator(mode="after")
    def dates(self):
        if self.start > self.end:
            raise ValueError("Check dates")
        return self


def cycle(day, close):
    end = day + relativedelta(day=close)
    return end if day <= end else day + relativedelta(months=1, day=close)


def cap_key(card, p, opened):
    if card["name"] == "Bilt Obsidian" and p.category in (
        "Groceries",
        "Online groceries",
    ):
        return ("Obsidian", p.day.year)
    for r in card["rules"]:
        if r["category"] == p.category and r.get("cap"):
            period = r.get("period", "quarter")
            group = r.get("pool", p.category)
            if period == "year":
                return (group, p.day.year)
            if period == "anniversary":
                return (
                    group,
                    p.day.year - int(p.day < opened + relativedelta(year=p.day.year)),
                )
    return (p.category, p.day.year, (p.day.month - 1) // 3)


def qualified(model, expression, label):
    hit = model.new_bool_var(label)
    model.add(expression >= 0).only_enforce_if(hit)
    model.add(expression < 0).only_enforce_if(hit.Not())
    return hit


def targeted(model, offers, name, rows, xs, use):
    payouts = []
    for o in offers:
        if o.card != name or not o.start.year <= rows[0].day.year <= o.end.year:
            continue
        matches = [
            int(p.amount * 100) * x
            for p, x in zip(rows, xs)
            if o.start <= p.day <= o.end
            and (not o.category or p.category == o.category)
            and (
                not o.merchant
                or p.merchant.strip().casefold() == o.merchant.strip().casefold()
            )
        ]
        if o.threshold == 0 and o.kind == "retention":
            payouts.append(o.reward * use)
        elif matches:
            payouts.append(
                o.reward * qualified(model, sum(matches) - max(o.threshold, 1), "offer")
            )
    return sum(payouts)


def flexible_on(billing, opened, end):
    return (
        billing.flexible
        and opened < date(2027, 1, 1)
        and (billing.legacy or end < opened + relativedelta(year=2027))
    )


def housing(model, rows, xs, billing, opened, cpp):
    groups = {}
    # A cycle can contain multiple housing payments. Its floor is per account.
    for p, x in zip(rows, xs):
        groups.setdefault(cycle(p.day, billing.close), []).append((p, x))
    # Opening awards and subsequent earnings enter in expiry order.
    # FIFO consumption means cumulative expired + redeemed must cover
    # all awards past their deadline. Undated opening cash is used last.
    deadlines = {}
    for award in billing.awards:
        deadline = expires(award.earned)
        deadlines[deadline] = deadlines.get(deadline, 0) + award.cents
    balance = billing.cash + sum(deadlines.values())
    removed = due = 0

    def expire_before(day):
        nonlocal balance, removed, due
        past = [d for d in deadlines if d < day]
        if not past:
            return 0
        due += sum(deadlines.pop(d) for d in past)
        lost = model.new_int_var(0, 10**11, "expired cash")
        model.add_max_equality(lost, [0, due - removed])
        balance = balance - lost
        removed = removed + lost
        return lost

    result = []
    for end, items in groups.items():
        flexible = flexible_on(billing, opened, end)
        rent = sum(int(p.amount * 100) * x for p, x in items if p.category == "Rent")
        spend = sum(int(p.amount * 100) * x for p, x in items if p.category != "Rent")
        points = model.new_int_var(0, 10**10, "housing points")
        redemption = earned = expired = restored = 0
        if flexible:
            # Redeem available cash chronologically. Future earnings cannot fund an earlier payment.
            for p, x in items:
                expired += expire_before(p.day)
                if p.category != "Rent":
                    addition = (
                        int(
                            (p.amount * 4).quantize(
                                Decimal(1), rounding="ROUND_HALF_UP"
                            )
                        )
                        * x
                    )
                    deadline = expires(p.day) if p.day.year < 9999 else date.max
                    deadlines[deadline] = deadlines.get(deadline, 0) + addition
                    balance = balance + addition
                    earned += addition
                else:
                    available = model.new_int_var(0, 10**11, "available")
                    model.add_division_equality(available, balance, 3)
                    unlocked = model.new_int_var(0, int(p.amount), "redeemed")
                    model.add_min_equality(unlocked, [available, int(p.amount) * x])
                    redemption += unlocked
                    removed = removed + 3 * unlocked
                    remaining = model.new_int_var(0, 10**11, "balance")
                    model.add(remaining == balance - 3 * unlocked)
                    balance = remaining
            model.add(points == redemption)
        else:
            active = qualified(model, rent - 1, "housing present")
            tiers = [
                qualified(model, 4 * spend - k * rent, "tier") for k in range(1, 5)
            ]
            multiplier = tiers[0] + sum(tiers)
            raw = model.new_int_var(0, 10**13, "weighted housing")
            model.add_multiplication_equality(raw, [rent, multiplier])
            whole = model.new_int_var(0, 10**10, "whole")
            model.add_division_equality(whole, raw, 400)
            model.add_max_equality(points, [250 * active, whole])
        if end < date.max:
            expired += expire_before(end + relativedelta(days=1))
        value = model.new_int_var(0, 10**12, "housing value")
        model.add_division_equality(value, points * cpp + 50, 100)
        result.append(
            dict(
                end=end.isoformat(),
                flexible=flexible,
                rent=rent,
                spend=spend,
                points=points,
                earned=earned,
                used=redemption * 3,
                restored=restored,
                expired=expired,
                balance=balance,
                value=value,
            )
        )
    return result
