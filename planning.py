import json
from decimal import Decimal as D, ROUND_HALF_UP
from dateutil.relativedelta import relativedelta
from datetime import date
from billing import Billing, housing, targeted, cap_key
from ortools.sat.python import cp_model
from fastapi import HTTPException

with open("travel.json") as f:
    graph = json.load(f, parse_float=D)


def routes(card, points, values, elite=False, opened=None, transfer=None):
    if transfer and opened and transfer < opened:
        raise HTTPException(422, "Transfer predates account opening.")
    legacy_hyatt = (
        card["name"] == "Chase Sapphire Preferred"
        and transfer
        and transfer <= date(2026, 9, 30)
    )
    if legacy_hyatt and not opened:
        raise HTTPException(
            422,
            "Enter the Sapphire opening date in My wallet for historical transfers.",
        )
    minimum = 2000 if card["name"].startswith("Bilt ") and not elite else 1000
    if card["name"] in graph["edges"] and (points < minimum or points % 1000):
        raise HTTPException(
            422, f"Enter at least {minimum:,} points in multiples of 1,000."
        )

    def visit(path, balance):
        node = path[-1]
        cpp = values.get(node, graph["values"].get(node, card["cpp"]))
        yield dict(
            path=path,
            points=balance,
            cpp=cpp,
            net=int((D(balance) * cpp).quantize(D(1), rounding=ROUND_HALF_UP)),
        )
        for dest, multiplier in graph["edges"].get(node, {}).items():
            if legacy_hyatt and opened < date(2026, 6, 15) and dest == "World of Hyatt":
                multiplier = 1
            if dest not in path:
                yield from visit(path + [dest], int(balance * multiplier))

    return sorted(visit([card["name"]], points), key=lambda x: -x["net"])


def optimize(
    cards,
    rows,
    limit,
    new,
    values,
    evaluate,
    opened,
    billing=None,
    offers=(),
    owned=None,
    mode="plan",
):
    billing = billing or Billing()
    cycles = []
    owned = set(owned or [])
    if all(opened.get(c["name"], date.min) > rows[0].day for c in cards):
        raise HTTPException(422, "No selected card was open for the earliest purchase.")

    model = cp_model.CpModel()
    assignments = [[] for p in rows]
    selected = []
    components = []
    ledgers = []
    for card in cards:
        name = card["name"]
        use = model.new_bool_var(name)
        selected.append(use)
        if mode in ("actual", "keep", "add") and name in owned:
            model.add(use == 1)
        if name.startswith("Bilt "):
            cycles.append((name, use))
        caps = {}
        start = opened.get(name, date(rows[0].day.year, 1, 1))
        anniversary = start + relativedelta(years=rows[0].day.year - start.year)
        c = card.get("credit")
        b = card.get("welcome")
        for version in card.get("welcomeVersions", []):
            if version["since"] <= start.isoformat() <= version["through"]:
                b = version
                break
        if b:
            deadline = start + relativedelta(
                months=b.get("months", 0), days=b.get("days", 0)
            )
        credits = {}
        welcome = []
        rewards = []
        choices = []
        promo = {}
        for i, p in enumerate(rows):
            x = model.new_bool_var(f"{name}-{i}")
            if mode == "actual":
                model.add(x == int(p.actual == name))
            choices.append(x)
            assignments[i].append(x)
            model.add(x <= use)
            if (
                p.category == "Rent"
                and billing.bilt_only
                and not name.startswith("Bilt ")
            ):
                model.add(x == 0)
            if p.day < start:
                model.add(x == 0)
            amount = int(p.amount * 100)
            info = evaluate(
                card,
                p.model_copy(
                    update={
                        "spent": D(0),
                        "valuations": values,
                        "grocery": billing.grocery,
                    }
                ),
            )
            if c and p.category == c["category"]:
                period = p.day >= anniversary
                prev = credits.get(period, 0)
                maximum = info["credit_limit"] * 100
                end = model.new_int_var(0, maximum, "hotel credit")
                model.add_min_equality(end, [maximum, prev + amount * x])
                credits[period] = end
                earned = model.new_int_var(0, amount * 100, "hotel points")
                unit = int(D(str(info["cpp"])) * 100) * int(info["rate"])
                model.add_division_equality(
                    earned, ((amount * x - end + prev) * unit + 5000), 10000
                )
                rewards.append(earned - info["fee"] * x)
            elif info["cap"] is None:
                rewards.append(info["net"] * x)
            else:
                key = cap_key(card, p, start)
                cap = info["cap"] * 100
                prev = caps.get(key, 0)
                end = model.new_int_var(0, cap, "used")
                model.add_min_equality(end, [cap, prev + amount * x])
                caps[key] = end
                # Rates in hundredths, values in hundredths of a cent.
                base = int(card["base"] * 100)
                extra = int(D(str(info["rate"])) * 100) - base
                cpp = int(D(str(info["cpp"])) * 100)
                earned = model.new_int_var(0, amount * 100, "earned")
                model.add_division_equality(
                    earned,
                    (base * amount * x + extra * (end - prev)) * cpp + 500000,
                    1000000,
                )
                rewards.append(earned - info["fee"] * x)
            if (
                name.startswith("Bilt ")
                and billing.rent_day
                and p.day.day == 1
                and p.category != "Rent"
            ):
                # Points in hundredths, including a possible split at Obsidian's cap.
                points = (
                    (amount * x + 2 * (end - prev))
                    if info["cap"]
                    else int(info["rate"]) * amount * x
                )
                promo.setdefault(p.day, []).append(points)
            if b and start <= p.day < deadline:
                welcome.append(amount * x)
        if mode == "plan" or name not in owned:
            model.add(sum(choices) >= use)
        offer = targeted(model, offers, name, rows, choices, use)
        ledger = []
        if name.startswith("Bilt "):
            ledger = housing(
                model,
                rows,
                choices,
                billing,
                start,
                int(values.get(name, D(card["cpp"])) * 100),
            )
        rent_day = []
        for items in promo.values():
            capped = model.new_int_var(0, 100000, "Rent Day bonus")
            model.add_min_equality(capped, [100000, sum(items)])
            value = model.new_int_var(0, 100000, "Rent Day value")
            model.add_division_equality(
                value,
                capped * int(values.get(name, D(card["cpp"])) * 100) + 5000,
                10000,
            )
            rent_day.append(value)
        ledgers.append(ledger)
        rebate = sum(credits.values())
        bonus = 0
        if welcome and new:
            qualifies = model.new_bool_var("welcome")
            model.add(sum(welcome) >= b["threshold"] * 100).only_enforce_if(qualifies)
            model.add(sum(welcome) < b["threshold"] * 100).only_enforce_if(
                qualifies.Not()
            )
            cents_bonus = (
                int(b["points"] * values.get(name, D(card["cpp"])))
                if "points" in b
                else b["value"] * 100
            )
            bonus = cents_bonus * qualifies
        components.append(
            dict(
                rewards=sum(rewards),
                rent_day=sum(rent_day),
                offer=offer,
                housing=sum(line["value"] for line in ledger),
                credit=rebate,
                bonus=bonus,
                fee=-card["annual"] * 100 * use,
            )
        )
    for xs in assignments:
        model.add_exactly_one(xs)
    if mode != "actual" and len(cycles) > 1:
        model.add(sum(x for _, x in cycles) <= 1)
    if mode == "drop":
        model.add(sum(selected) == len(owned) - 1)
    else:
        model.add(sum(selected) <= limit)
    net = sum(sum(c.values()) for c in components)
    model.maximize(net * (len(cards) + 1) - sum(selected))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 5
    solver.parameters.num_search_workers = 4
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise HTTPException(
            422, "No allocation found within five seconds. Try fewer purchases."
        )
    return dict(
        optimal=status == cp_model.OPTIMAL,
        net=solver.value(net),
        cards=[
            dict(
                name=card["name"],
                cycles=[
                    {
                        k: v if k in ("end", "flexible") else solver.value(v)
                        for k, v in line.items()
                    }
                    for line in ledger
                ],
                **{k: solver.value(v) for k, v in parts.items()},
            )
            for card, parts, use, ledger in zip(cards, components, selected, ledgers)
            if solver.value(use)
        ],
        allocation=[
            next(card["name"] for card, x in zip(cards, xs) if solver.value(x))
            for xs in assignments
        ],
    )
