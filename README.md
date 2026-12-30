# CardIQ · Credit card rewards optimizer

[![CI](https://github.com/suheum-heo/card-iq/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/suheum-heo/card-iq/actions/workflows/ci.yml)

**[Start the interactive walkthrough →](https://suheum-heo.github.io/card-iq/?tour=1)**   ·   [Open the app](https://suheum-heo.github.io/card-iq/)   ·   [Validation report](validation/REPORT.md)   ·   [Developer guide](docs/guide.md)

CardIQ answers two questions. Which card should you use today? And how much more could you earn by planning a year of purchases around spending caps, fees and credits?

In the fictional demo, **reassigning 15 purchases across the same four cards increased estimated annual net rewards from &#36;132.52 to &#36;280.74**. The **&#36;148.22 simulated net improvement** comes from card selection under the sample assumptions. Spending stays at &#36;6,993.72.

[![CardIQ annual insights showing the original and optimized allocations for the same purchases](docs/images/insights.png)](https://suheum-heo.github.io/card-iq/?tour=1)

## Explore the demo

The [seven-step walkthrough](https://suheum-heo.github.io/card-iq/?tour=1) runs real calculations in an isolated sample wallet. No sign-in, setup or personal statements required. Use **Back** and **Next** to explore, or press **Escape** to return to your own workspace.

| Compare a purchase | Optimize a portfolio | Audit a statement |
| --- | --- | --- |
| [![Calculator ranking four cards for a dining purchase](docs/images/calculator.png)](docs/images/calculator.png) | [![Annual portfolio with a card assignment for each purchase](docs/images/portfolio.png)](docs/images/portfolio.png) | [![Statement audit showing a rewards mismatch on a takeout purchase](docs/images/statements.png)](docs/images/statements.png) |
| Switch dining to gas and inspect the winning card’s math. | Lower the card limit and see which purchases move. | Find the $12 takeout charge that earned 12 points against an expected 36. |

## Architecture

![Two ways to run CardIQ. The browser uses a Pyodide worker and HiGHS. The local app uses FastAPI and OR-Tools. Both share Python rules and planning constraints.](docs/architecture.svg)

The first calculator result uses the bundled [card catalog](cards.json). Starting the tour loads Python and the solver in a background worker. Merchant classification, account elections and hotel credits use the Python engine. In the hosted demo, CSV contents and wallet data stay in the browser.

The local app uses PostgreSQL for persistent wallets, Redis for cached plans and a scheduled [issuer monitor](monitor.py). GitHub Pages displays a review snapshot. Both solvers use the same [planning model](planning.py), though ties and time limits can produce different allocations.

## Engineering challenges

| Problem | Implementation |
| --- | --- |
| **A purchase can cross a cap.** Only part of the charge earns the bonus rate. | [The rules engine](engine.py) splits eligible spend from base-rate spend. [Billing logic](billing.py) tracks shared caps and resets by quarter, calendar year or account anniversary. |
| **The best card today can be a poor choice for the year.** A purchase can consume a limited bonus or help meet a welcome threshold. | [The optimizer](planning.py) assigns each purchase to one eligible card, constrains wallet size and maximizes net value after fees, credits and bonuses. The simulator provides a chronological greedy comparison. |
| **The same model needs to run in a browser.** The local CP-SAT solver depends on native libraries. | [A HiGHS adapter](browser/solver.py) converts conditional constraints and integer operations to a mixed-integer model, then checks the returned solution against the integer constraints before displaying it. |
| **A refund can arrive after an award expires.** Adding the entire redemption back can overstate the balance. | [Cash replay](cash_replay.py) tracks the original expiration of each redeemed amount. [Reconciliation](reconcile.py) separates restored and forfeited balances and exposes uncertain partial-return assumptions. |

## How correctness is tested

- **130 reward cases across 30 U.S. cards.** [Expected values](validation/reference.py) are maintained separately from the production catalog. The [report](validation/REPORT.md) distinguishes published issuer examples from calculations derived from published rates.
- **16 exhaustive portfolio checks.** For each six-purchase case with three available cards and a two-card limit, [the tests](test_crosschecks.py) enumerate all 189 valid assignments and verify both the solver’s objective and the value of its chosen allocation.
- **2,880 calculator comparisons.** [Cross-runtime tests](check-quotes.mjs) compare the TypeScript calculator with Python across dates, caps, foreign fees and point valuations.

These checks validate the model. Actual merchant coding, account-specific eligibility and issuer rounding can change posted rewards. See the [issuer source index](CATALOG.md) and [case-by-case results](validation/results.csv).

## Run locally

Requires Python 3.13, Node.js 22, PostgreSQL and Redis on macOS or Linux.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
npm ci
npm run build
sh services.sh
.venv/bin/uvicorn app:app --port 8134
```

Open [CardIQ](http://127.0.0.1:8134/) or the [API reference](http://127.0.0.1:8134/docs). Keep the single-user API on localhost.

```sh
.venv/bin/python -m unittest
node check-quotes.mjs
```

The [developer guide](docs/guide.md) covers CSV formats, rule configuration, solver assumptions, local services and browser builds. A [lightweight calculator](https://suheum-heo.github.io/card-iq/lite/) is also available.
