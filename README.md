# CardIQ

[Take the guided tour](https://suheum-heo.github.io/card-iq/?tour=1) · [Try the full app](https://suheum-heo.github.io/card-iq/) · [Validation report](validation/REPORT.md) · [Card catalog](CATALOG.md)

CardIQ compares credit card rewards for one purchase and optimizes a year of spending across a wallet. A card that wins on dinner tonight may use up a bonus cap that would save more on a later purchase.

![CardIQ comparing a $150 dining purchase across four cards](preview.png)

## How it works

- **Rules engine** — FastAPI evaluates date-specific JSON rules, merchant exclusions, shared spending caps, credits and foreign fees. Point valuations are editable.
- **Portfolio optimizer** — Google OR-Tools CP-SAT assigns purchases to cards under annual fees, opening dates, spending thresholds and billing-cycle constraints. Compare the result with a chronological greedy simulation.
- **Reconciliation** — Match CSV purchases to recorded rewards, trace refunds and compare alternative rounding methods. PostgreSQL stores local wallet snapshots. Redis caches planning results.
- **Validation** — 67 automated tests and 130 public rate cases across 30 cards. The report distinguishes issuer examples from rate-derived and synthetic tests. These checks do not establish real-world posting accuracy.

## Try it without signing in

The [live demo](https://suheum-heo.github.io/card-iq/) opens with a fictional four-card wallet and 15 purchases. Try **Portfolio → Optimize portfolio**, then **Insights → Analyze year** to compare the recorded choices with the suggested allocation. **Statements → Load synthetic example → Check rewards** shows a mismatch and an unchecked purchase. **Reset demo** clears the tab’s wallet saves and reloads the sample data.

The calculator uses the bundled card catalog for common purchases, without waiting for Python. **Quick tour** opens an isolated sample workspace and starts the worker in the background. Back and Next navigate all seven workflows. Escape or Finish tour restores the original workspace.

The browser build runs the Python rules in a Web Worker using [Pyodide](https://github.com/pyodide/pyodide/tree/0.29.3). It loads [HiGHS](https://github.com/ERGO-Code/HiGHS) for mixed-integer optimization on demand. The first advanced calculation can take a few seconds. [Try the lightweight calculator](https://suheum-heo.github.io/card-iq/lite/) for a smaller download.

| Capability | GitHub Pages | Local app |
| --- | --- | --- |
| Rewards, imports, statements and transfers | Python in the browser | Python via FastAPI |
| Portfolio and insights | HiGHS adapter, integer solution checks | OR-Tools CP-SAT |
| Wallet snapshots | Tab-scoped session storage | PostgreSQL |
| Issuer monitoring | Public review snapshot | Daily checks while running |

Both builds use the same planning rules. Tied allocations and time-limited solutions can differ. The demo sends no financial data to an API. Use fictional records only. Keep the local single-user API private.

## Run locally

Install Python 3.13, Node 22, PostgreSQL and Redis with their command-line tools on PATH. Run from the project root on macOS or Linux.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
npm ci
npm run build
sh services.sh
.venv/bin/uvicorn app:app --port 8134
```

Open http://127.0.0.1:8134 or /docs for the API. Rebuild after frontend edits. Run .venv/bin/python -m unittest for engine tests and node check.mjs with Chrome installed and the server running for the browser smoke test.

Edit cards.json and restart the server to update the issuer snapshot. Use unique names. Base and rate are points per USD or percentage points for cash cards (cash uses cpp 1). cpp means cents per point. fee is a percentage on foreign purchases. The first matching category rule wins. Optional quarter is 1–4 and repeats yearly. Exclusions match trimmed merchant names ignoring case. A cap defaults to quarterly. A shared pool can reset annually by calendar year or account anniversary. Use one capped rule per category per card. The calculator assumes equal prior qualifying spend across cards.

Simulations accept unquoted comma-separated rows with ISO date, positive USD amount, category (use the exact labels from Calculator), US or Foreign, optional merchant and optional exact card name. Use an empty merchant field before a card name when needed. Transactions run in date order with input order breaking ties. Only the chosen card consumes its cap. Equal net values favor file order. The greedy strategy does not plan future purchases. Rewards and fees round separately to cents, half up. Unsaved inputs reset on reload.

## Local services and wallets

Install PostgreSQL and Redis with their command line utilities on PATH. Run `sh services.sh` before starting Uvicorn. Use `sh services.sh stop` after shutting down Uvicorn. Both services use private Unix sockets in .local. Keep this directory private and back up PostgreSQL before removing it. The web app is single-user and unauthenticated. Bind only to loopback. Avoid account numbers and sensitive merchant data.

My wallet saves a named snapshot of selected cards, settings, valuations and up to 500 transaction rows in PostgreSQL. Choose a saved wallet after reload. Updates check version numbers. Change the name to save a separate copy. The initial history is sample data. Replace it in Simulator before saving personal purchases. Calculator → Add to simulator appends one entry. Auto category maps a small sample of four-digit MCCs, defaulting to Other.

## Portfolio and travel

Portfolio uses OR-Tools CP-SAT for a single calendar year, sorted chronologically. Each purchase goes to exactly one selected card. The solver maximizes rounded net cents, breaking ties in favor of fewer cards. It charges full annual fees on used cards. Enter opening dates in My wallet. Purchases before opening are ineligible. A fixed-card simulation is omitted if it cannot cover the entire history. A blank date assumes availability throughout the history and January 1 for planning. Welcome bonuses are opt-in and assume eligibility for the public offer. The window starts on opening day and ends just before the configured calendar-month or day offset. Only purchases in the supplied year count. The Sapphire hotel credit uses the opening anniversary as a proxy for statement-cycle resets. The credited portion earns no points. The solver reports whether it proved optimality in five seconds. Redis caches proven results for ten minutes and is optional. Simulator separately reports incremental rewards including the hotel credit but excluding annual fees and welcome bonuses.

Card entries require annual fees in whole dollars, rates and cpp to two decimals at most, and caps in whole dollars. Optional credit and welcome objects use the examples in cards.json. Travel enumerates simple paths through travel.json, rounding down to whole points at every transfer. Partner valuations apply after Compare redemptions. Portfolio uses card valuations directly. No live pricing, availability checks or transfers are performed.

## Importing USD card activity

In Simulator, open Import bank CSV. Choose negative purchases for a Chase-style export or positive purchases for a positive-charge export. A separate Debit column takes precedence and expects positive charges. Use UTF-8 comma-separated files up to 3 MB and 500 purchases. The first row must contain headers. Dates use MM/DD/YYYY or YYYY-MM-DD. A synthetic example follows.

```csv
Transaction Date,Post Date,Description,Category,Type,Amount,Memo
12/01/2026,12/02/2026,"Lunch, Inc",Food & Drink,Sale,-18.50,
12/02/2026,12/03/2026,Payment,,Payment,20.00,
```

Date, Description, Debit, Credit is also supported. Quoted commas in merchants become spaces. Recognized payment, return, refund, fee and credit rows are skipped. Refunds are not netted. Check signs, duplicates, statement adjustments, merchant labels and unrecognized categories before using a result. No FX conversion is performed. Missing Country or Location defaults to US. Preview goes to local FastAPI. Replace simulator history changes the draft. Save or update My wallet to persist it. No connection to a bank is required.

## Issuer coverage

The December 29, 2026 snapshot models selected public terms. Follow the source links in My wallet and Travel before relying on estimates. The snapshot is the fallback for dates without explicit historical overrides. Recheck offers, cardholder eligibility and statement terms against your own agreement. Point valuations are assumptions.

- [Sapphire Preferred](https://creditcards.chase.com/rewards-credit-cards/sapphire/preferred) uses Chase hotel for qualifying portal hotels and Chase Travel for other qualifying portal bookings. Select Gas for eligible EV charging. Limited promotions and special vacation rental rules are omitted.
- [Freedom Unlimited](https://creditcards.chase.com/cash-back-credit-cards/freedom/unlimited) uses the public cash back schedule. Its 3% foreign fee remains an unverified planning assumption.
- [Altitude Connect](https://www.usbank.com/credit-cards/altitude-connect-visa-signature-credit-card.html) combines gas and EV purchases under Gas. Select US Bank prepaid only for qualifying Travel Center prepaid car and hotel purchases. Choose Other for excluded store types when merchant matching misses them.
- [Bilt Blue](https://support.biltrewards.com/hc/en-us/articles/42897766682381-Bilt-Card-2-0-Program-Overview) has separate billing-cycle calculations in Portfolio and Insights. Calculator and Simulator show standalone purchase rewards only.

Use portal categories only for qualifying bookings. Other issuers fall back to base earning for those labels. Only model purchases you can actually charge. Travel compares six shared partners from [Chase](https://www.chase.com/sapphire-cards/personal/preferred) and [Bilt](https://support.biltrewards.com/hc/en-us/articles/19086448638989-Bilt-s-Transfer-Partners). Use multiples of 1,000. Blue status requires at least 2,000 Bilt points. The direct row is your configured opportunity value, not a guaranteed cash redemption.

## Annual insights and offers

[The 30-card source index](CATALOG.md) covers selected products and variants. Start in My wallet. Select cards you actually hold, set dates, add eligible offers, then enter or import one calendar year in Simulator. In Insights, assign a card to all rows or use the individual selectors. Save My wallet to persist edits. An actual result requires every purchase to have a valid open card. The chart totals are spend, not rewards.

Insights compares estimated earnings on recorded cards with an optimized allocation holding every selected card and paying the same full fees. Missed value requires a proven optimum. It also models adding at most one eligible catalog candidate or dropping exactly one card and reoptimizing. These independent comparisons use the complete history and ignore Portfolio's card limit. They are annual what-if calculations, not account actions. Eligibility, lost balances, credit history, non-spend benefits, application constraints and tax effects are outside the model. Student, secured and REI cards are opt-in acquisition candidates. Check manually for other eligibility restrictions. A partial year still incurs full annual fees.

Targeted and retention offers use inclusive dates and a once-only fixed USD reward when qualifying purchases reach the entered threshold. Optional category and exact merchant filters narrow spend. A zero-threshold retention offer applies for holding the card during the analysis year. Eligible offers stack. Never enter an already modeled benefit twice. There is no automatic offer enrollment or issuer account access.

## Billing and dated terms

Portfolio and Insights use Bilt settings from My wallet and allow at most one Bilt product. Use posting dates and eligible net purchases, with Rent for housing payments through Bilt. Each cycle closes on the chosen day, clamped to month end. The housing-only model groups multiple payments, applies 25%, 50%, 75% and 100% spend thresholds, and includes a 250-point floor per qualifying cycle. Rent Day doubles eligible first-day points subject to the monthly bonus cap. The Obsidian grocery election shares a calendar-year cap across grocery labels. Flexible mode earns 4% Bilt Cash and automatically redeems available cents in row order at three cents per point up to one point per housing dollar. The model assumes a pre-2027 opening for flexible mode and uses closing dates to approximate the anniversary transition in 2027. Enter dated opening balances by award date and remaining dollars. Each expires at the end of the same month one year later. The earliest expiry is spent first, following [Bilt Cash guidance](https://support.biltrewards.com/hc/en-us/articles/40132420650509-Bilt-Cash). Enter only additional balances without a known date as undated cash. CardIQ treats these as available indefinitely and spends them last. Unredeemed cash is displayed separately and has no objective value. See [Bilt terms](https://www.biltrewards.com/terms/bilt-card-offer-terms).

The model assumes good standing. Partial cycles, activity outside the supplied year, exact promotion timestamps, undated cash expiry, non-housing redemptions, reversals, manual redemption elections and issuer-specific posting adjustments are not reconstructed. Do not count excluded purchases. Restrict Rent to Bilt if other cards cannot pay the charge. Otherwise the model assumes the charge is possible on any card with no processing fee.

Dated examples include the [June 15 Sapphire changes](https://media.chase.com/news/Meet-the-New-Chase-Sapphire-Preferred) and the [Aeroplan category transition](https://creditcards.chase.com/travel-credit-cards/aircanada/aeroplan). Welcome versions use the supplied opening date. The launch-day Sapphire offer is limited to the observation date because the announcement does not establish its ending date. Other dates fall back to the public snapshot when welcome offers are enabled. This is not a complete historical archive.

## Monitoring

The running server checks public catalog and transfer URLs once per day. Run `.venv/bin/python monitor.py` for an immediate scan. My wallet → Daily source checks shows missing pages and changes to numeric terms relative to the first readable baseline in .local/review.json. It sends no wallet data. The scanner can miss wording changes, reassignment of unchanged numbers and dynamic content. Promotions and APR changes can produce unrelated alerts. Inspect the source before editing cards.json and restarting the server. No offer is automatically accepted or applied by the scanner.

## Checking issuer statements

Statements is independent of Simulator and Insights. It compares posted earnings against CardIQ in native points, miles or cash-back dollars. The actual-card allocation in Insights is still a model. It cannot prove what the issuer awarded.

1. Select one card. Use a redacted CSV spanning at most 62 days, up to 500 purchases. Remove account numbers and personal identifiers. [Purchase template](templates/statement.csv). Use a unique pseudonymous transaction ID if joining files. Enter dates as YYYY-MM-DD or MM/DD/YYYY. Post Date takes precedence. Select the purchase sign. Debit amounts are always positive.
2. Fill Rewards on the purchase rows, upload a [separate ledger](templates/rewards.csv), or enter an issuer earnings total. Never enter a points balance in place of earnings. Blank means unknown, and zero is an observation. Rewards without IDs need a unique posted date, matching merchant description and absolute purchase amount. Duplicate matches are rejected. Extra reward rows are counted separately.
3. Review opening dates and Bilt cycle settings in My wallet first. Supply eligible spend or hotel credit already used in the applicable opening period. The default is zero. Explicit recognized Category takes priority over MCC. With no code, a limited set of merchant names can suggest a category. Unknown codes fall back to Other. Check flagged suggestions in Preview import or Statements. Rounding is a hypothesis. Compare ties up, ties to even and truncation by purchase, category and period. These settings affect statement checks only. Cash uses cents. Housing is added separately.
4. Inspect differences and unchecked purchases separately. A matching total can hide offsetting errors. Fees, redemptions, welcome bonuses, separate account offers and statement credits do not belong in the purchase earnings total. For a linked return in Statements, include Type (Refund, Return or Reversal), a distinct Transaction ID and Original Transaction ID. Supply the refund magnitude in Amount or Credit and any reward reversal as a nonpositive value. CardIQ rounds remaining spend at the original rate. Missing reward records leave the net row unchecked. Unlinked returns are skipped. Capped and hotel-credit purchases require a scenario in Calculation settings. Both reverse the last dollars first. Posted restores only eligible usage in the original allowance when the refund posts. Restate recomputes from the sale date. Neither is a confirmed issuer policy. Include both complete cycles for Bilt. Everyday returns reduce spend when posted. Later housing returns reverse the original multiplier. Prior minimum-floor awards require review. Flexible housing reversals retain each original cash expiration, even across an option change. Expired portions are forfeited. For partial returns, choose proportional or remaining-rent estimation and the order of award slices to unwind. These are hypothetical scenarios. Enter Bilt Cash Redeemed on original Rent rows in $0.03 increments, including zero, or leave blank for maximum. On everyday returns in flexible mode, enter Bilt Cash Reversed as a positive dollar amount or zero. This debits the original expiry month and requires sufficient remaining cash in that month. Use Pacific posting dates and input order for same-day events. See [Bilt Cash terms §1.6](https://www.bilt.com/terms/bilt-cash). Bilt housing uses full cycle activity and is compared in the period total only. Export JSON before leaving the tab if needed. Exports include merchant descriptions.

The local POST /api/reconcile route uses no wallet writes or Redis caching. The input stays in this tab until cleared or unmounted. Use only on a trusted computer. Run node check-statements.mjs against the running server for a synthetic browser check. The Bilt cycle benchmark in test_reconcile.py is from the [issuer's worked example](https://support.biltrewards.com/hc/en-us/articles/42897766682381-Bilt-Card-2-0-Program-Overview). No personal issuer statement is bundled.

## Public validation without statements

The [issuer validation report](validation/REPORT.md) links to all 30 products and separates official calculator outputs, published examples, conditional offers and rate-derived test cases. [Downloadable results](validation/results.csv) show native units. These figures exclude personal data. The independent reference is in validation/reference.py. Review it against issuer disclosures before changing expected values.

Run `.venv/bin/python -m validation.report` to run the full offline suite and generate local results. Add `--live` to send simulated purchases to the running localhost server. Neither mode sends purchases to issuers. Use `node check-statements.mjs` for Chrome verification of the statement screen including the REI and Capital One Entertainment cases.

## Build the full browser demo

After installing Node dependencies, run `npm run guest` with Python 3 and curl on PATH. The build downloads a pinned WebAssembly runtime and verifies dependency hashes. Serve with `python3 -m http.server 8140 --bind 127.0.0.1 -d guest-dist`. Run `node check-guest.mjs` to exercise all tabs, wallet isolation and 130 cases. Pass the live URL as its first argument to test a deployment. Publish only the generated guest-dist files. The lite calculator can be served in the lite subdirectory.

Run `node check-tour.mjs` to test both viewport sizes and `node measure-load.mjs http://127.0.0.1:8140/` for three uncached first-result timings. With the local Python environment installed, `node check-quotes.mjs` checks 2,880 calculator outputs against Python.

## Build the lightweight calculator

Activate the Python virtual environment and run `npm run pages`. Serve the generated directory with `python -m http.server 8138 --bind 127.0.0.1 -d pages-dist` and run `node check-demo.mjs` in another terminal. Only the contents of pages-dist belong on GitHub Pages.
