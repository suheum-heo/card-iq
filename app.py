from dateutil.relativedelta import relativedelta
from datetime import datetime, timezone
import sys

if sys.platform != "emscripten":
    import monitor
from billing import Billing, Offer, cap_key
from contextlib import asynccontextmanager
import asyncio
from imports import preview
from reconcile import Statement, compare_statement
from fastapi.responses import JSONResponse
import csv
from planning import optimize, routes, graph

if sys.platform == "emscripten":

    def cached(payload, compute):
        return compute()

else:
    from storage import cached, wallets, save_wallet
import json
from datetime import date
from decimal import Decimal as D, ROUND_HALF_UP
from fastapi import FastAPI, Query, HTTPException
from typing import Annotated
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, model_validator

from classification import MCC, classify, excluded
from pydantic import PrivateAttr


async def daily():
    while True:
        data = monitor.read()
        latest = max(
            (item["checked"] for item in data.values()),
            default="2000-01-01T00:00:00+00:00",
        )
        delay = (
            86400
            - (
                datetime.now(timezone.utc) - datetime.fromisoformat(latest)
            ).total_seconds()
        )
        await asyncio.sleep(max(0, delay))
        try:
            await asyncio.to_thread(monitor.scan)
        except OSError:
            await asyncio.sleep(3600)


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(daily())
    try:
        yield
    finally:
        task.cancel()


app = FastAPI(lifespan=lifespan)


@app.get("/api/reviews")
def reviews():
    return {
        k: {
            key: v
            for key, v in item.items()
            if key in ("status", "added", "removed", "checked")
        }
        for k, item in monitor.read().items()
    }


app.post("/api/import")(preview)
with open("cards.json") as f:
    cards = json.load(f, parse_float=D)


class Purchase(BaseModel):
    opened: dict[str, date] = {}
    actual: str = ""
    grocery: bool = False
    amount: D = Field(gt=0, le=10000000, decimal_places=2)
    category: str = "Auto"
    mcc: str = Field(default="", pattern=r"^(?:[0-9]{4})?$")

    _source: str = PrivateAttr(default="Entered category")

    @model_validator(mode="after")
    def classify(self):
        if self.category == "Auto":
            self.category, self._source = classify("", self.mcc, self.merchant)
        if self.category not in {
            *MCC.values(),
            "Other",
            *(rule["category"] for card in cards for rule in card["rules"]),
        }:
            raise ValueError("Unknown category")
        return self

    day: date
    foreign: bool = False
    merchant: str = ""
    spent: D = Field(default=D(0), ge=0, le=10000000, decimal_places=2)
    valuations: dict[str, D] = {}


def cents(value):
    return int(D(value).quantize(D("1"), rounding=ROUND_HALF_UP))


def evaluate(card, p):
    cap = None
    base = card["base"]
    rate = base
    eligible = p.amount
    reason = "Base rate"
    rules = card["rules"]
    if p.grocery and card["name"] == "Bilt Obsidian":
        rules = [r for r in rules if r["category"] != "Dining"] + [
            dict(category=k, rate=3, cap=25000, period="year", pool="Obsidian")
            for k in ("Groceries", "Online groceries")
        ]
    for rule in rules:
        if rule.get("since", "") > p.day.isoformat():
            continue
        if rule["category"] != p.category:
            continue
        if (
            rule.get("quarter", (p.day.month - 1) // 3 + 1)
            != (p.day.month - 1) // 3 + 1
        ):
            reason = "Outside bonus quarter"
            continue
        if excluded(p.merchant, rule.get("exclude", [])):
            reason = "Merchant excluded"
            continue
        rate = (
            rule["after"]
            if rule.get("through", "9999-12-31") < p.day.isoformat()
            else rule["rate"]
        )
        reason = p.category
        if "cap" in rule:
            cap = rule["cap"]
            eligible = min(p.amount, max(D(0), rule["cap"] - p.spent))
            reason += f" · ${eligible:.2f} eligible under ${rule['cap']} cap"
        break
    cpp = D(card["cpp"])
    override = p.valuations.get(card["name"])
    if not card.get("cash") and override is not None and 0 < override <= 100:
        cpp = override
    units = eligible * rate + (p.amount - eligible) * base
    credit = 0
    credit_limit = 0
    if card.get("credit", {}).get("category") == p.category:
        c = card["credit"]
        credit_limit = (
            c["before"] if c.get("since", "") > p.day.isoformat() else c["limit"]
        )
        covered = min(p.amount, max(D(0), credit_limit - p.spent))
        credit = cents(covered * 100)
        units = (p.amount - covered) * rate
        reason += " · hotel credit excluded from point earnings"
    fee = cents(p.amount * card["fee"]) if p.foreign else 0
    return dict(
        cap=cap,
        category=p.category,
        name=card["name"],
        cash=bool(card.get("cash")),
        rewardLabel=card.get("rewardLabel"),
        cpp=float(cpp),
        source=p._source,
        units=float(units),
        rate=float(rate if eligible else base),
        base=float(base),
        split=0 < eligible < p.amount,
        reason=reason,
        fee=fee,
        credit=credit,
        credit_limit=credit_limit,
        net=cents(units * cpp) - fee + credit,
    )


@app.post("/api/compare")
def compare(p: Purchase):
    return sorted(
        [evaluate(c, p) for c in cards if p.opened.get(c["name"], date.min) <= p.day],
        key=lambda r: -r["net"],
    )


@app.get("/api/cards")
def wallet():
    return cards


@app.post("/api/simulate")
def simulate(
    history: list[Purchase], included: Annotated[list[str] | None, Query()] = None
):
    pool = [c for c in cards if not included or c["name"] in included]
    if not pool:
        raise HTTPException(422, "Select cards")
    results = []
    for fixed in [None, *pool]:
        spent = {}
        total = 0
        for p in sorted(history, key=lambda x: x.day):
            choices = []
            for card in ([fixed] if fixed else pool):

                start = p.opened.get(card["name"], date.min)
                key = (card["name"], *cap_key(card, p, start))
                if start > p.day:
                    continue
                if card.get("credit", {}).get("category") == p.category:

                    key = (
                        card["name"],
                        p.category,
                        p.day.year
                        - int(
                            p.day < start + relativedelta(years=p.day.year - start.year)
                        ),
                    )
                row = evaluate(card, p.model_copy(update={"spent": spent.get(key, 0)}))
                choices.append((row, key))
            if not choices:
                if fixed:
                    total = None
                    break
                raise HTTPException(422, "No selected card was open for this purchase.")
            winner, key = max(choices, key=lambda pair: pair[0]["net"])
            total += winner["net"]
            if winner["cap"] is not None or winner["credit"]:
                spent[key] = spent.get(key, 0) + (
                    D(winner["credit"]) / 100 if winner["credit"] else p.amount
                )
        if total is None:
            continue
        results.append(
            dict(name=fixed["name"] if fixed else "Best at each purchase", net=total)
        )
    return results


cards_by_name = {c["name"]: c for c in cards}


@app.post("/api/reconcile")
def reconcile(s: Statement):
    if s.card not in cards_by_name:
        raise HTTPException(422, "Select a catalog card.")
    try:
        report = compare_statement(s, cards_by_name[s.card], Purchase, evaluate)
    except (ValueError, csv.Error) as exc:
        raise HTTPException(422, str(exc)) from None
    return JSONResponse(report, headers={"Cache-Control": "no-store"})


if sys.platform != "emscripten":
    app.get("/api/wallets")(wallets)
Value = Annotated[D, Field(gt=0, le=100, decimal_places=2)]


class Plan(BaseModel):
    offers: list[Offer] = Field(default=[], max_length=100)
    billing: Billing = Billing()
    opened: dict[str, date] = {}
    cards: list[str] = Field(min_length=1)
    history: list[Purchase] = Field(max_length=500)
    values: dict[str, Value] = {}
    limit: int = Field(default=4, ge=1, le=100)
    new: bool = False
    restricted: bool = False

    @model_validator(mode="after")
    def opening_awards(self):
        if self.history:
            self.billing.check_opening(min(p.day for p in self.history))
        return self

    def candidates(self):
        if (
            self.billing.bilt_only
            and any(p.category == "Rent" for p in self.history)
            and not any(n.startswith("Bilt ") for n in self.cards)
        ):
            raise HTTPException(
                422, "Select a Bilt card or disable the Bilt-only housing setting."
            )
        if (
            len(set(self.cards)) != len(self.cards)
            or not set(self.cards) <= cards_by_name.keys()
        ):
            raise HTTPException(422, "Choose valid cards.")
        return [c for c in cards if c["name"] in self.cards]


class Saved(Plan):
    name: str = Field(min_length=1, max_length=60, pattern=r"^\S.*")
    version: int = Field(default=0, ge=0)


@app.put("/api/wallets")
def save(s: Saved):
    s.candidates()
    return save_wallet(
        s.name, s.version, s.model_dump(mode="json", exclude={"name", "version"})
    )


@app.post("/api/optimize")
def plan(s: Plan):
    selected = s.candidates()
    if len({p.day.year for p in s.history}) != 1:
        raise HTTPException(422, "Use purchases from one calendar year.")
    return cached(
        "v4" + str(selected) + s.model_dump_json(),
        lambda: optimize(
            selected,
            sorted(s.history, key=lambda p: p.day),
            s.limit,
            s.new,
            s.values,
            evaluate,
            s.opened,
            s.billing,
            s.offers,
        ),
    )


@app.post("/api/insights")
def insights(s: Plan):
    pool = s.candidates()
    rows = sorted(s.history, key=lambda p: p.day)
    if len({p.day.year for p in rows}) != 1:
        raise HTTPException(422, "Use one calendar year of purchases.")
    if sum(n.startswith("Bilt ") for n in s.cards) > 1:
        raise HTTPException(422, "Select only the Bilt account you hold for Insights.")

    def solve(mode, options, limit):
        return optimize(
            options,
            rows,
            limit,
            s.new,
            s.values,
            evaluate,
            s.opened,
            s.billing,
            s.offers,
            s.cards,
            mode,
        )

    def compute():
        current = solve("keep", pool, len(pool))
        actual = None
        if all(
            p.actual in s.cards
            and (
                not s.billing.bilt_only
                or p.category != "Rent"
                or p.actual.startswith("Bilt ")
            )
            and s.opened.get(p.actual, date.min) <= p.day
            for p in rows
        ):
            actual = solve("actual", pool, len(pool))
        add = drop = None
        warnings = []
        for mode, options, count in [
            (
                "add",
                [
                    c
                    for c in cards
                    if s.restricted
                    or c in pool
                    or not any(
                        k in c["name"] for k in ("Student", "Secured", "REI Co-op")
                    )
                ],
                len(pool) + 1,
            ),
            ("drop", pool, len(pool) - 1),
        ]:
            if count < 1:
                continue
            try:
                result = solve(mode, options, count)
                names = {c["name"] for c in result["cards"]}
                delta = result["net"] - current["net"]
                if not result["optimal"] or not current["optimal"]:
                    warnings.append(mode + " comparison reached the time limit")
                    continue
                if mode == "add" and delta > 0:
                    add = dict(name=next(iter(names - set(s.cards))), delta=delta)
                if mode == "drop" and delta > 0:
                    drop = dict(name=next(iter(set(s.cards) - names)), delta=delta)
            except HTTPException:
                warnings.append(mode + " scenario unavailable")
        return dict(
            optimal=current["optimal"] and not warnings,
            current=current,
            actual=actual,
            add=add,
            drop=drop,
            warnings=warnings,
        )

    return cached("insights4" + str(cards) + s.model_dump_json(), compute)


@app.get("/api/travel")
def partners():
    return graph


class Trip(BaseModel):
    opened: date | None = None
    transfer: date | None = None
    elite: bool = False
    card: str
    points: int = Field(gt=0, le=100000000)
    values: dict[str, Value] = {}


@app.post("/api/travel")
def travel(t: Trip):
    if t.card not in cards_by_name or cards_by_name[t.card].get("cash"):
        raise HTTPException(422, "Select a points card.")
    return routes(
        cards_by_name[t.card], t.points, t.values, t.elite, t.opened, t.transfer
    )


if sys.platform != "emscripten":
    app.mount("/", StaticFiles(directory="dist", html=True, check_dir=False))
