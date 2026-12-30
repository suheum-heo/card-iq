"""Deterministic statement replay. All balances and award slices are integer cents."""

from collections import Counter
from datetime import date
from decimal import ROUND_HALF_UP
from billing import cycle, expires, flexible_on


def replay_cash(s, opened, rows, refunds, audit, elections, debits):
    b = s.billing
    events = []
    for p, line, uid, *_ in rows:
        if not flexible_on(b, opened, cycle(p.day, b.close)):
            continue
        events.append((p.day, line, p, uid, None))
        for day, n, value, _, rid in refunds.get(uid, []):
            events.append((day, n, p, uid, (value, rid)))
    if not events:
        return None
    by_id = {a["refund"]: a for a in audit}
    # None represents additional undated opening cash. Spend it last.
    balances = Counter({None: b.cash})
    for a in b.awards:
        balances[expires(a.earned)] += a.cents

    def key(d):
        return d or date.max

    def expire(day, inclusive=False):
        return sum(
            balances.pop(d)
            for d in list(balances)
            if d and (d < day or inclusive and d == day)
        )

    reversed_cash = Counter()
    payments = []
    redemptions = {}
    returned = Counter()
    points = expired = restored = forfeited = earned = gross = 0
    closing = cycle(max([p.day for p, *_ in rows] + [e[0] for e in events]), b.close)
    for day, line, p, uid, refund in sorted(events):
        expired += expire(day)
        if p.category != "Rent":
            if refund:
                if line not in debits:
                    raise ValueError(
                        f"Enter Bilt Cash Reversed on everyday refund line {line}, including zero if applicable."
                    )
                amount = debits[line]
                expiry = expires(p.day)
                reversed_cash[uid] += amount
                if (
                    reversed_cash[uid]
                    > int((p.amount * 4).quantize(1, rounding=ROUND_HALF_UP))
                    or balances[expiry] < amount
                ):
                    raise ValueError(
                        "Cash reversal exceeds original modeled earnings or available cash of that expiry. Review manually."
                    )
                balances[expiry] -= amount
                by_id[refund[1]]["cash_debit"] = amount
                continue
            addition = int((p.amount * 4).quantize(1, rounding=ROUND_HALF_UP))
            balances[expires(day)] += addition
            earned += addition
            continue
        if not refund:
            unlocked = min(int(p.amount), sum(balances.values()) // 3)
            elected = elections.get(line, unlocked * 3)
            if elected > unlocked * 3:
                raise ValueError(
                    f"Bilt Cash redemption exceeds available cash or payment limit on line {line}."
                )
            unlocked = elected // 3
            payments.append(dict(line=line, points=unlocked, manual=line in elections))
            points += unlocked
            gross += unlocked * 3
            need = unlocked * 3
            slices = {}
            for d in sorted(balances, key=key):
                if not need:
                    break
                used = min(need, balances[d])
                if used:
                    slices[d] = used
                    balances[d] -= used
                    need -= used
            redemptions[uid] = (unlocked, slices)
            continue
        value, rid = refund
        unlocked, slices = redemptions[uid]
        returned[uid] += value
        remaining = p.amount - returned[uid]
        if remaining and s.partial == "review":
            raise ValueError(
                "Choose a partial Bilt housing scenario in Calculation settings."
            )
        if s.partial == "proportional":
            # Round the cumulative reversal once so split refunds cannot drift.
            target = int(
                (returned[uid] * unlocked / p.amount).quantize(
                    1, rounding=ROUND_HALF_UP
                )
            )
        else:
            target = max(0, unlocked - int(remaining))
        reverse = target - (unlocked - sum(slices.values()) // 3)
        points -= reverse
        need = reverse * 3
        details = []
        for d in sorted(slices, key=key, reverse=s.lots == "latest"):
            amount = min(need, slices[d])
            if not amount:
                continue
            need -= amount
            slices[d] -= amount
            lost = bool(d and d < day)
            if lost:
                forfeited += amount
            else:
                balances[d] += amount
                restored += amount
            details.append(
                dict(expires=d.isoformat() if d else None, cents=amount, forfeited=lost)
            )
        by_id[rid].update(reversed=reverse, cash_lots=details)
    expired += expire(closing, True)
    return dict(
        cash_debits=sum(reversed_cash.values()),
        payments=payments,
        points=points,
        earned=earned,
        redeemed=gross,
        expired=expired,
        restored=restored,
        forfeited=forfeited,
        balance=sum(balances.values()),
        through=closing.isoformat(),
        undated=b.cash,
        partial=s.partial,
        lots=s.lots,
    )
