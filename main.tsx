import issuerReviews from "./issuer-reviews.json";
import { Guide, TourMode, useSample } from "./Tour";
import {
  quickQuote,
  guestCards,
  request,
  guest,
  sampleHistory,
  sampleBank,
  walletKey,
} from "./guest";
import { demo, repo, snapshot, choices, examples, estimate } from "./demo";
import { StatementCheck } from "./StatementCheck";
import React from "react";
import { createRoot } from "react-dom/client";
import { useState, useEffect, useRef } from "react";
import {
  Layers,
  Play,
  SlidersHorizontal,
  Utensils,
  Globe2,
  ChevronDown,
  RotateCcw,
  Trophy,
  Info,
  CalendarDays,
  Wallet,
  Calculator,
  ChevronRight,
} from "lucide-react";
import "./style.css";
type Row = {
  credit: number;
  name: string;
  net: number;
  fee: number;
  cpp: number;
  units: number;
  rate: number;
  base: number;
  split: boolean;
  cash: boolean;
  rewardLabel?: string;
  category: string;
  reason: string;
  source: string;
};
const money = (n: number) =>
  (n / 100).toLocaleString("en-US", { style: "currency", currency: "USD" });
const today = new Date();
const initial = {
  amount: "150.00",
  category: "Dining",
  foreign: false,
  day: new Date(+today - today.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 10),
  spent: "0",
  merchant: "",
  mcc: "",
};
type Card = {
  name: string;
  cash?: boolean;
  source: string;
  historySource?: string;
  note: string;
  reviewed: string;
  annual: number;
  credit?: { category: string; limit: number };
  welcome?: {
    threshold: number;
    value?: number;
    points?: number;
    months?: number;
    days?: number;
  };
};
type Entry = {
  actual?: string;
  day: string;
  amount: string;
  category: string;
  foreign: boolean;
  merchant: string;
};
type Settings = {
  restricted: boolean;
  billing: Billing;
  offers: Offer[];
  opened: Record<string, string>;
  cards: string[];
  limit: number;
  new: boolean;
  values: Record<string, number>;
};
type Saved = Settings & { history: Entry[]; name: string; version: number };
type Allocation = {
  net: number;
  optimal: boolean;
  cards: {
    name: string;
    rewards: number;
    rent_day: number;
    offer: number;
    housing: number;
    cycles: Cycle[];
    credit: number;
    bonus: number;
    fee: number;
  }[];
  allocation: string[];
};
const categories = [
  "Dining",
  "Groceries",
  "Online groceries",
  "Travel",
  "Chase Travel",
  "Chase hotel",
  "US Bank prepaid",
  "Capital One hotel/car",
  "Capital One vacation rental",
  "Capital One flight",
  "Capital One Entertainment",
  "REI",
  "Entertainment",
  "United Airlines",
  "Direct hotel",
  "Southwest",
  "Marriott",
  "IHG",
  "Avios flight",
  "Air Canada",
  "Gas",
  "Streaming",
  "Drugstores",
  "Rent",
  "Other",
];
function parse(history: string): Entry[] {
  if (!history.trim()) return [];
  return history
    .trim()
    .split("\n")
    .map((line, i) => {
      const [
        day,
        amount,
        category,
        location,
        merchant = "",
        actual = "",
        ...extra
      ] = line.split(",").map((s) => s.trim());
      if (
        extra.length ||
        !["US", "Foreign"].includes(location) ||
        !categories.includes(category)
      )
        throw Error("Check simulator row " + (i + 1));
      return {
        day,
        amount,
        category,
        foreign: location === "Foreign",
        merchant,
        actual,
      };
    });
}
async function api(path: string, body?: unknown, method = "POST") {
  const r = await request(
    "/api/" + path,
    body
      ? {
          method,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : {},
  );
  const data = await r.json();
  if (!r.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : "Check amounts, dates and values.",
    );
  return data;
}
type Offer = {
  card: string;
  kind: string;
  start: string;
  end: string;
  threshold: number;
  reward: number;
  category: string;
  merchant: string;
};
type Billing = {
  awards: { earned: string; cents: number }[];
  rent_day: boolean;
  bilt_only: boolean;
  close: number;
  cash: number;
  grocery: boolean;
  flexible: boolean;
  legacy: boolean;
};
const defaults: Billing = {
  awards: [],
  close: 31,
  rent_day: true,
  bilt_only: false,
  cash: 0,
  grocery: false,
  flexible: false,
  legacy: false,
};
type Cycle = {
  end: string;
  flexible: boolean;
  spend: number;
  rent: number;
  points: number;
  expired: number;
  balance: number;
  earned: number;
  used: number;
};
type Delta = { name: string; delta: number };
type Analysis = {
  current: Allocation;
  actual?: Allocation;
  add?: Delta;
  drop?: Delta;
  warnings: string[];
};
function Breakdown({ card: c }: { card: Allocation["cards"][number] }) {
  return (
    <article>
      Purchase rewards after foreign fees {money(c.rewards)} · Housing{" "}
      {money(c.housing)}
      {c.rent_day > 0 && " · Rent Day " + money(c.rent_day)}
      <br />
      Credit {money(c.credit)} · Welcome {money(c.bonus)} · Offers{" "}
      {money(c.offer)} · Fee {money(c.fee)}
      {c.cycles
        .filter((t) => t.spend || t.rent)
        .map((t) => (
          <p className="cycle" key={t.end}>
            <b>Cycle ending {t.end}</b>
            <br />
            {money(t.spend)} everyday · {money(t.rent)} housing ·{" "}
            {t.points.toLocaleString()} housing points
            {t.flexible && (
              <>
                <br />
                Bilt Cash · {money(t.earned)} earned · {money(t.used)} redeemed
                · {money(t.balance)} left{" "}
                {t.expired > 0 && <> · {money(t.expired)} expired</>}
              </>
            )}
          </p>
        ))}
    </article>
  );
}
function Preferences({
  settings: s,
  change,
}: {
  settings: Settings;
  change: (s: Settings) => void;
}) {
  const b = s.billing;
  function update(v: Partial<Billing>) {
    change({ ...s, billing: { ...b, ...v } });
  }
  return (
    <>
      <details>
        <summary>
          <b>Bilt billing cycle</b>
          <ChevronDown />
        </summary>
        <article>
          <p>
            Use posting dates. Enter eligible Bilt housing payments as Rent.
            Portfolio and Insights group payments by closing date. Use one Bilt
            account.
          </p>
          <label>
            Closing day (31 for month end)
            <span>
              <select
                value={b.close}
                onChange={(e) => update({ close: +e.target.value })}
              >
                {Array.from({ length: 31 }, (_, i) => (
                  <option key={i}>{i + 1}</option>
                ))}
              </select>
            </span>
          </label>
          <label className="tick">
            <input
              type="checkbox"
              checked={b.grocery}
              onChange={(e) => update({ grocery: e.target.checked })}
            />
            Obsidian grocery election
          </label>
          <label className="tick">
            <input
              type="checkbox"
              checked={b.rent_day}
              onChange={(e) => update({ rent_day: e.target.checked })}
            />
            Rent Day double points on the first (1,000 bonus points per month)
          </label>
          <label className="tick">
            <input
              type="checkbox"
              checked={b.bilt_only}
              onChange={(e) => update({ bilt_only: e.target.checked })}
            />
            Only allow Rent on Bilt
          </label>
          <label className="tick">
            <input
              type="checkbox"
              checked={b.flexible}
              onChange={(e) => update({ flexible: e.target.checked })}
            />
            Flexible Bilt Cash
          </label>
          {b.flexible ? (
            <>
              <label>
                Undated opening Bilt Cash ($)
                <span>
                  <input
                    type="number"
                    min="0"
                    max="100000"
                    step=".01"
                    defaultValue={b.cash / 100}
                    onChange={(e) =>
                      update({ cash: Math.round(+e.target.value * 100) })
                    }
                  />
                </span>
              </label>
              <p>
                Enter dated opening awards separately. Use remaining amounts
                only. The earliest expiry is used first.
              </p>
              {b.awards.map((a, i) => (
                <div key={i}>
                  <label>
                    Earned on
                    <span>
                      <input
                        type="date"
                        value={a.earned}
                        onChange={(e) =>
                          update({
                            awards: b.awards.map((v, j) =>
                              i === j ? { ...v, earned: e.target.value } : v,
                            ),
                          })
                        }
                      />
                    </span>
                  </label>
                  <label>
                    Remaining ($)
                    <span>
                      <input
                        type="number"
                        min=".01"
                        step=".01"
                        value={a.cents / 100}
                        onChange={(e) =>
                          update({
                            awards: b.awards.map((v, j) =>
                              i === j
                                ? {
                                    ...v,
                                    cents: Math.round(+e.target.value * 100),
                                  }
                                : v,
                            ),
                          })
                        }
                      />
                    </span>
                  </label>
                  <button
                    type="button"
                    onClick={() =>
                      update({ awards: b.awards.filter((_, j) => j !== i) })
                    }
                  >
                    Remove award
                  </button>
                </div>
              ))}
              <button
                type="button"
                disabled={b.awards.length >= 100}
                onClick={() =>
                  update({ awards: [...b.awards, { earned: "", cents: 0 }] })
                }
              >
                Add dated award
              </button>
              <label className="tick">
                <input
                  type="checkbox"
                  checked={b.legacy}
                  onChange={(e) => update({ legacy: e.target.checked })}
                />
                Kept flexible mode after anniversary
              </label>
              <p>
                Assumes maximum redemption of available cash at each payment.
                For accounts opened before 2027. Otherwise the housing tiers
                apply.
              </p>
            </>
          ) : (
            <p>
              Housing-only tiers use total cycle spend. The minimum is 250
              points per eligible cycle.
            </p>
          )}
          <a
            href="https://www.biltrewards.com/terms/bilt-card-offer-terms"
            target="_blank"
            rel="noreferrer"
          >
            Bilt offer terms
          </a>
        </article>
      </details>
      <details>
        <summary>
          <b>Account offers ({s.offers.length})</b>
          <ChevronDown />
        </summary>
        <article>
          {s.offers.map((o, i) => (
            <p className="cycle" key={i}>
              {o.card} · {o.kind} · {money(o.reward)} after {money(o.threshold)}{" "}
              · {o.start} – {o.end} {o.category} {o.merchant}
              <button
                onClick={() =>
                  change({ ...s, offers: s.offers.filter((_, j) => i !== j) })
                }
              >
                Remove
              </button>
            </p>
          ))}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const f = e.currentTarget;
              const d = Object.fromEntries(new FormData(f)) as Record<
                string,
                string
              >;
              if (d.start > d.end) {
                (
                  f.elements.namedItem("end") as HTMLInputElement
                ).setCustomValidity("Choose a later end date");
                f.reportValidity();
                return;
              }
              change({
                ...s,
                offers: [
                  ...s.offers,
                  {
                    card: d.card,
                    kind: d.kind,
                    start: d.start,
                    end: d.end,
                    threshold: Math.round(+d.threshold * 100),
                    reward: Math.round(+d.reward * 100),
                    category: d.category,
                    merchant: d.merchant.trim(),
                  },
                ],
              });
              f.reset();
            }}
          >
            <label>
              Card
              <span>
                <select name="card">
                  {s.cards.map((n) => (
                    <option key={n}>{n}</option>
                  ))}
                </select>
              </span>
            </label>
            <label>
              Type
              <span>
                <select name="kind">
                  <option value="spend">Targeted spend</option>
                  <option value="retention">Retention</option>
                </select>
              </span>
            </label>
            <label>
              First day
              <span>
                <input type="date" name="start" required />
              </span>
            </label>
            <label>
              Last day
              <span>
                <input
                  type="date"
                  name="end"
                  required
                  onInput={(e) => e.currentTarget.setCustomValidity("")}
                />
              </span>
            </label>
            <label>
              Spend required ($)
              <span>
                <input
                  name="threshold"
                  type="number"
                  required
                  step=".01"
                  min="0"
                  defaultValue="0"
                />
              </span>
            </label>
            <label>
              One-time value ($)
              <span>
                <input
                  name="reward"
                  type="number"
                  min=".01"
                  step=".01"
                  required
                />
              </span>
            </label>
            <label>
              Category
              <span>
                <select name="category">
                  <option value="">Any category</option>
                  {categories.map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </span>
            </label>
            <label>
              Exact merchant (optional)
              <span>
                <input name="merchant" />
              </span>
            </label>
            <p>
              Retention with zero spend applies to a kept card. Offers stack in
              Portfolio and Insights. Enter only eligible offers.
            </p>
            <button className="primary">Add offer</button>
          </form>
        </article>
      </details>
    </>
  );
}
function Insights({
  settings,
  history,
  edit,
}: {
  settings: Settings;
  history: string;
  edit: (v: string) => void;
}) {
  const [data, setData] = useState<Analysis>();
  const [notice, msg] = useState("");
  const [busy, wait] = useState(false);
  let entries: Entry[] = [];
  let invalid = false;
  try {
    entries = parse(history);
  } catch {
    invalid = true;
  }
  useSample(
    analyze,
    !invalid &&
      entries.length > 0 &&
      new Set(entries.map((p) => p.day.slice(0, 4))).size === 1,
  );
  if (invalid) return <section>Check the rows in Simulator first.</section>;
  if (!entries.length)
    return <section>Enter purchases in Simulator first.</section>;
  const sorted = [...entries].sort((a, b) => a.day.localeCompare(b.day));
  if (new Set(entries.map((r) => r.day.slice(0, 4))).size > 1)
    return <section>Choose purchases from a single year in Simulator.</section>;
  const amounts = Array(12).fill(0) as number[];
  const groups: Record<string, number> = {};
  for (const p of sorted) {
    const n = Math.round(+p.amount * 100);
    amounts[+p.day.slice(5, 7) - 1] += n;
    groups[p.category] = (groups[p.category] || 0) + n;
  }
  const total = amounts.reduce((a, b) => a + b, 0);
  const options = settings.cards.map((n) => <option key={n}>{n}</option>);
  function assign(name: string, index?: number) {
    edit(
      entries
        .map((p, i) =>
          [
            p.day,
            p.amount,
            p.category,
            p.foreign ? "Foreign" : "US",
            p.merchant,
            index === undefined || index === i ? name : p.actual,
          ].join(","),
        )
        .join("\n"),
    );
    setData(undefined);
    msg("");
  }
  async function analyze() {
    wait(true);
    msg("");
    try {
      setData(await api("insights", { ...settings, history: sorted }));
    } catch (e) {
      msg(String(e));
    } finally {
      wait(false);
    }
  }
  return (
    <>
      <div className="grid">
        <section>
          <h2>Annual spending</h2>
          <h1 className="total">{money(total)}</h1>
          <p>
            {entries.length} {entries.length === 1 ? "purchase" : "purchases"} ·{" "}
            {sorted[0].day.slice(0, 4)}
          </p>
          <div className="bars">
            {amounts.map((n, i) => (
              <div title={money(n)} key={i}>
                <div
                  style={{
                    height: Math.max(1, (94 * n) / Math.max(...amounts, 1)),
                  }}
                />
                {"JFMAMJJASOND"[i]}
              </div>
            ))}
          </div>
          {Object.entries(groups)
            .sort((a, b) => b[1] - a[1])
            .map(([k, n]) => (
              <div key={k} className="line">
                {k}
                <b>{money(n)}</b>
              </div>
            ))}
          <details>
            <summary>
              <b>Monthly totals</b>
            </summary>
            {amounts.map((n, i) => (
              <p key={i}>
                {new Date(2026, i, 1).toLocaleString("en-US", {
                  month: "long",
                })}{" "}
                · {money(n)}
              </p>
            ))}
          </details>
        </section>
        <section>
          <h2>Rewards opportunity</h2>
          <p>
            Assign the card used for each purchase. The comparison keeps the
            same cards and fees. Values estimate earnings from your history. Use
            a full year for renewal decisions.
          </p>
          <label>
            Set all purchases to
            <span>
              <select
                disabled={busy}
                value=""
                onChange={(e) => assign(e.target.value)}
              >
                <option disabled value="">
                  Choose a card
                </option>
                {options}
              </select>
            </span>
          </label>
          <details>
            <summary>
              <b>
                Card used per purchase ({entries.filter((r) => r.actual).length}
                /{entries.length})
              </b>
            </summary>
            {entries.map((p, i) => (
              <label key={i}>
                {p.day} · {p.merchant || p.category} ·{" "}
                {money(Math.round(+p.amount * 100))}
                <span>
                  <select
                    disabled={busy}
                    value={p.actual || ""}
                    onChange={(e) => assign(e.target.value, i)}
                  >
                    <option value="">Unknown</option>
                    {options}
                  </select>
                </span>
              </label>
            ))}
          </details>
          <button className="primary" disabled={busy} onClick={analyze}>
            {busy ? "Optimizing…" : "Analyze year"}
          </button>
          <p role="status">{notice}</p>
          {data && (
            <>
              {data.actual ? (
                <>
                  <div className="line">
                    Cards used · estimated net<b>{money(data.actual.net)}</b>
                  </div>
                  {data.current.optimal && (
                    <div className="line gain">
                      Missed value
                      <b>{money(data.current.net - data.actual.net)}</b>
                    </div>
                  )}
                </>
              ) : (
                <p>
                  Choose an open wallet card for every row to see missed value.
                </p>
              )}
              <div className="line">
                {data.current.optimal ? "Best allocation" : "Best found"}
                <b>{money(data.current.net)}</b>
              </div>
              <h3>One change at a time</h3>
              <p>
                Modeled annual changes against the same wallet. Includes full
                fees. Non-spend perks, eligibility and credit impact are outside
                this calculation.
              </p>
              {data.add ? (
                <div className="line">
                  Add {data.add.name}
                  <b>+{money(data.add.delta)}</b>
                </div>
              ) : (
                <p>No verified gain from adding a card.</p>
              )}
              {data.drop ? (
                <div className="line">
                  Review renewal of {data.drop.name}
                  <b>+{money(data.drop.delta)}</b>
                </div>
              ) : (
                <p>No verified gain from dropping a card.</p>
              )}
              {data.warnings.map((w) => (
                <p key={w}>{w}</p>
              ))}
              {[data.actual, data.current].map(
                (r, i) =>
                  r && (
                    <details key={i}>
                      <summary>
                        <b>{i ? "Optimized" : "Recorded"} breakdown</b>
                      </summary>
                      {r.cards.map((c) => (
                        <div key={c.name}>
                          <h4>{c.name}</h4>
                          <Breakdown card={c} />
                        </div>
                      ))}
                    </details>
                  ),
              )}
              <details>
                <summary>
                  <b>Suggested cards by purchase</b>
                </summary>
                {sorted.map((p, i) => (
                  <p className="cycle" key={i}>
                    {p.day} · {p.merchant || p.category} ·{" "}
                    {money(Math.round(+p.amount * 100))}
                    <br />
                    {p.actual || "Unknown"} → {data.current.allocation[i]}
                  </p>
                ))}
              </details>
            </>
          )}
        </section>
      </div>
    </>
  );
}
function Planner({
  history,
  settings,
  change,
}: {
  history: string;
  settings: Settings;
  change: (s: Settings) => void;
}) {
  const [result, setResult] = useState<Allocation>();
  const [status, msg] = useState("");
  const [rows, setRows] = useState<Entry[]>([]);
  useSample(run);
  async function run() {
    msg("Solving…");
    setResult(undefined);
    try {
      const entries = parse(history).sort((a, b) => a.day.localeCompare(b.day));
      setRows(entries);
      setResult(await api("optimize", { ...settings, history: entries }));
      msg("");
    } catch (e) {
      msg(String(e));
    }
  }
  return (
    <div className="grid">
      <section>
        <h2>Annual portfolio</h2>
        <p>
          Uses purchases from Simulator and cards selected in My wallet. Include
          one calendar year. Each purchase goes to one card.
        </p>
        <label>
          Maximum cards
          <span>
            <select
              value={settings.limit}
              onChange={(e) => change({ ...settings, limit: +e.target.value })}
            >
              {settings.cards.map((_, i) => (
                <option key={i}>{i + 1}</option>
              ))}
            </select>
          </span>
        </label>
        <label className="tick">
          <input
            type="checkbox"
            checked={settings.new}
            onChange={(e) => change({ ...settings, new: e.target.checked })}
          />
          Include welcome offers
        </label>
        <p>
          Blank opening dates assume January 1 of the simulation year. Only
          recorded purchases count. Full annual fees apply. Hotel credits reset
          on approximate anniversaries.
        </p>
        <button
          className="primary"
          disabled={status === "Solving…"}
          onClick={run}
        >
          Optimize portfolio
        </button>
        <p role="status">{status}</p>
      </section>
      <section>
        <h2>Annual net value</h2>
        {!result ? (
          <p>
            Run the optimizer to compare combinations after fees and credits.
          </p>
        ) : (
          <>
            <h2>
              {money(result.net)}{" "}
              <small>
                {result.optimal
                  ? "Optimal for these inputs"
                  : "Time limit · best found"}
              </small>
            </h2>
            {result.cards.map((c) => (
              <details open key={c.name}>
                <summary>
                  <b>{c.name}</b>
                </summary>
                <Breakdown card={c} />
              </details>
            ))}
            <h3>Purchase allocation</h3>
            {rows.map((r, i) => (
              <p key={i}>
                {r.day} · {r.category} · {money(Math.round(+r.amount * 100))} →{" "}
                {result.allocation[i]}
              </p>
            ))}
          </>
        )}
      </section>
    </div>
  );
}
type Route = { path: string[]; points: number; net: number; cpp: number };
function Travel({
  cards,
  settings,
  change,
}: {
  cards: Card[];
  settings: Settings;
  change: (s: Settings) => void;
}) {
  const [sources, links] = useState<string[]>([]);
  const eligible = cards.filter(
    (c) =>
      [
        "Bilt Blue",
        "Bilt Palladium",
        "Bilt Obsidian",
        "Chase Sapphire Preferred",
      ].includes(c.name) && settings.cards.includes(c.name),
  );
  const travelForm = useRef<HTMLFormElement>(null);
  const [partners, list] = useState<Record<string, number>>({});
  const [routes, show] = useState<Route[]>([]);
  const [error, msg] = useState("");
  useEffect(() => {
    api("travel")
      .then((data) => {
        list(data.values);
        links(data.sources);
      })
      .catch((e) => msg(String(e)));
  }, []);
  useSample(
    () => travelForm.current?.requestSubmit(),
    Object.keys(partners).length > 0,
  );
  if (!eligible.length)
    return (
      <section>Select Sapphire Preferred or a Bilt card in My wallet.</section>
    );
  return (
    <div className="grid">
      <section>
        <h2>Transfer partners</h2>
        <p>
          Six selected programs. Use multiples of 1,000 points. Bilt Blue status
          requires at least 2,000. Values are editable estimates.
          {sources.map((url, i) => (
            <React.Fragment key={url}>
              {" "}
              <a href={url} target="_blank" rel="noreferrer">
                {["Chase ratios", "Bilt ratios", "Chase steps"][i]}
              </a>
            </React.Fragment>
          ))}
        </p>
        <form
          ref={travelForm}
          onChange={() => show([])}
          onSubmit={async (e) => {
            e.preventDefault();
            const data = new FormData(e.currentTarget);
            const values = { ...settings.values };
            for (const k of Object.keys(partners))
              values[k] = Number(data.get(k));
            change({ ...settings, values });
            try {
              show(
                await api("travel", {
                  card: data.get("card"),
                  points: Number(data.get("points")),
                  elite: data.has("elite"),
                  opened: settings.opened[String(data.get("card"))] || null,
                  transfer: data.get("transfer") || null,
                  values,
                }),
              );
              msg("");
            } catch (e) {
              msg(String(e));
            }
          }}
        >
          <label>
            Points card
            <span>
              <select name="card">
                {eligible.map((c) => (
                  <option key={c.name}>{c.name}</option>
                ))}
              </select>
            </span>
          </label>
          <label>
            Points available
            <span>
              <input
                type="number"
                min="1"
                max="100000000"
                name="points"
                defaultValue="25000"
                required
              />
            </span>
          </label>
          <label>
            Transfer date (optional)
            <span>
              <input name="transfer" type="date" />
            </span>
          </label>
          <p>
            Blank uses current ratios. Only Sapphire to Hyatt has a historical
            rate. Set the opening date in My wallet for transfers through
            September 2026.
          </p>
          <label className="tick">
            <input name="elite" type="checkbox" />
            Bilt Silver, Gold or Platinum status
          </label>
          {Object.entries(partners).map(([k, v]) => (
            <label key={k}>
              {k} · cents per point
              <span>
                <input
                  name={k}
                  type="number"
                  min=".01"
                  max="100"
                  step=".01"
                  required
                  defaultValue={settings.values[k] ?? v}
                />
              </span>
            </label>
          ))}
          <button className="primary" disabled={!Object.keys(partners).length}>
            Compare redemptions
          </button>
          {error}
        </form>
      </section>
      <section>
        <h2>Redemption value</h2>
        {!routes.length && (
          <p>
            Compare the selected transfer partners with your own point
            valuation.
          </p>
        )}
        {routes.map((r, i) => (
          <details open className={i ? "" : "best"} key={r.path.join()}>
            <summary>
              <b>
                {r.path.length === 1
                  ? "Direct redemption"
                  : r.path.slice(1).join(" → ")}
              </b>
              <aside>{money(r.net)}</aside>
            </summary>
            <article>
              {r.points.toLocaleString()} points × {r.cpp}¢
            </article>
          </details>
        ))}
      </section>
    </div>
  );
}
type Review = {
  checked: string;
  status: string;
  added?: string[];
  removed?: string[];
};
function WalletView({ filter }: { filter: string }) {
  const [review, show] = useState<Record<string, Review>>({});
  useEffect(() => {
    api("reviews")
      .then(show)
      .catch(() => show({}));
  }, []);

  const [cards, setCards] = useState<
    Array<
      Card & {
        name: string;
        base: number;
        cash: boolean;
        fee: number;
        rules: Array<{
          category: string;
          rate: number;
          quarter?: number;
          period?: string;
          since?: string;
          through?: string;
          after?: number;
          cap?: number;
          exclude?: string[];
        }>;
      }
    >
  >([]);
  useEffect(() => {
    request("/api/cards")
      .then((r) => r.json())
      .then(setCards)
      .catch(() => setCards([]));
  }, []);
  return (
    <section>
      <h2>
        Issuer catalog <small>{cards.length} cards</small>
      </h2>
      <details>
        <summary>
          <b>{guest ? "Source check snapshot" : "Daily source checks"}</b>
        </summary>
        <article>
          {guest
            ? "Showing the last recorded checks. Run locally for scheduled checks."
            : "Public pages are checked while CardIQ runs. Changes require manual review."}{" "}
          A stable signal does not guarantee identical terms. Review the source
          manually when automated checks cannot read the terms.
          {Object.entries(issuerReviews).map(([url, note]) => (
            <p className="cycle" key={url}>
              <a href={url} target="_blank" rel="noreferrer">
                {note.title}
              </a>{" "}
              · Manually reviewed {note.date}
              <br />
              {note.scope}
            </p>
          ))}
          <h4>Automated checks</h4>
          {Object.entries(review).map(([url, r]) => (
            <p className="cycle" key={url}>
              <a href={url} target="_blank" rel="noreferrer">
                {new URL(url).pathname.split("/").pop()}
              </a>{" "}
              ·{" "}
              {r.status === "Unavailable"
                ? "Automated check unavailable"
                : r.status}{" "}
              · {r.checked.slice(0, 10)}
              {r.status === "Changed" && (
                <>
                  <br />
                  Added {r.added?.join(", ")} · Removed {r.removed?.join(", ")}
                </>
              )}
            </p>
          ))}
        </article>
      </details>
      {cards
        .filter((c) => c.name.toLowerCase().includes(filter.toLowerCase()))
        .map((c) => (
          <details
            open={!!filter || c.name === "Chase Sapphire Preferred"}
            key={c.name}
          >
            <summary>
              <b>{c.name}</b>
            </summary>
            <article>
              Annual fee ${c.annual} · Base {c.base}
              {c.cash ? "%" : "×"} · Foreign fee {c.fee}%
              <p>
                <a href={c.source} target="_blank" rel="noreferrer">
                  Issuer terms
                </a>{" "}
                · Reviewed {c.reviewed}
              </p>
              <p>{c.note}</p>
              {c.historySource && (
                <p>
                  <a target="_blank" rel="noreferrer" href={c.historySource}>
                    June 15, 2026 changes
                  </a>{" "}
                  · Gas 1× → 3× and credit $50 → $100. A 100,000-point welcome
                  offer was observed on launch day. Other opening dates use the
                  snapshot offer.
                </p>
              )}
              {c.credit && (
                <div>
                  ${c.credit.limit} annual {c.credit.category} credit
                </div>
              )}
              {c.welcome && (
                <div>
                  Public offer ·{" "}
                  {c.welcome.points
                    ? c.welcome.points.toLocaleString() + " points"
                    : "$" + c.welcome.value}{" "}
                  after ${c.welcome.threshold} in{" "}
                  {c.welcome.months
                    ? c.welcome.months + " months"
                    : c.welcome.days + " days"}
                </div>
              )}
              {c.rules.map((r) => (
                <div key={r.category}>
                  {r.category} · {r.rate}
                  {c.cash ? "%" : "×"} {r.quarter && "in Q" + r.quarter}{" "}
                  {r.cap &&
                    "on the first $" +
                      r.cap +
                      " per " +
                      (r.period || "quarter")}{" "}
                  {r.since && " from " + r.since}{" "}
                  {r.through &&
                    " through " + r.through + " then " + r.after + "×"}{" "}
                  {r.exclude && "excluding " + r.exclude.join(", ")}
                </div>
              ))}
            </article>
          </details>
        ))}
    </section>
  );
}
function Importer({ apply }: { apply: (v: string) => void }) {
  const [preview, setPreview] = useState<{
    rows: string[];
    review: string[];
    unknown: number;
    skipped: number;
  }>();
  const [error, msg] = useState("");
  return (
    <details>
      <summary>
        <b>Import bank CSV</b>
      </summary>
      <article>
        <p>
          {guest ? (
            <>
              Preview runs in this browser. Use fictional data only.{" "}
              <a
                download="sample-bank.csv"
                href={
                  "data:text/csv;charset=utf-8," +
                  encodeURIComponent(sampleBank)
                }
              >
                Download sample CSV
              </a>
            </>
          ) : (
            "Use a USD export with Date and Amount or Debit columns. The local server reads the file for preview. Remove account numbers first."
          )}
        </p>
        <form
          onChange={() => {
            setPreview(undefined);
            msg("");
          }}
          onSubmit={async (e) => {
            e.preventDefault();
            const form = new FormData(e.currentTarget);
            const file = form.get("csv") as File;
            try {
              if (file.size > 3000000) throw Error("Use a CSV under 3 MB.");
              setPreview(
                await api("import", {
                  text: await file.text(),
                  negative: form.get("sign") === "negative",
                }),
              );
            } catch (e) {
              msg(String(e));
            }
          }}
        >
          <label>
            CSV file
            <input name="csv" type="file" accept=".csv,text/csv" required />
          </label>
          <label>
            Purchase amounts
            <span>
              <select name="sign">
                <option value="negative">Negative (Chase)</option>
                <option value="positive">Positive</option>
              </select>
            </span>
          </label>
          <button className="primary">Preview import</button>
        </form>
        {error}
        {preview && (
          <>
            <p>
              {preview.rows.length}{" "}
              {preview.rows.length === 1 ? "purchase" : "purchases"} ·{" "}
              {preview.skipped} skipped · {preview.unknown} marked Other
              {preview.review.map((note) => (
                <span key={note}>
                  <br />
                  {note}
                </span>
              ))}
            </p>
            <textarea
              aria-label="Import preview"
              readOnly
              rows={6}
              style={{ width: "100%" }}
              value={preview.rows.join("\n")}
            />
            <p>
              Missing country defaults to US. Check categories and locations.
              Refunds are excluded.
            </p>
            <button
              className="primary"
              onClick={() => {
                apply(preview.rows.join("\n"));
                setPreview(undefined);
              }}
            >
              Replace simulator history
            </button>
          </>
        )}
      </article>
    </details>
  );
}
function Simulator({
  grocery,
  opened,
  included,
  values,
  history,
  edit,
}: {
  included: string[];
  grocery: boolean;
  opened: Record<string, string>;
  history: string;
  edit: (s: string) => void;
  values: Record<string, number>;
}) {
  const [result, setResult] = useState<{ name: string; net: number }[]>([]);
  const [error, report] = useState("");
  const [replaying, setReplaying] = useState(false);
  useSample(run);
  async function run() {
    try {
      setReplaying(true);
      const data = parse(history).map((r) => ({
        ...r,
        grocery,
        opened,
        valuations: values,
      }));
      const res = await request(
        "/api/simulate?" +
          new URLSearchParams(included.map((n) => ["included", n])),
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        },
      );
      if (!res.ok) throw Error();
      setResult(await res.json());
      report("");
    } catch {
      report("Simulation failed. Check the purchase rows and selected cards.");
    } finally {
      setReplaying(false);
    }
  }
  return (
    <div className="grid">
      <section>
        <h2>Purchase history</h2>
        <Importer
          apply={(v) => {
            edit(v);
            setResult([]);
            report("");
          }}
        />
        <p>
          One row per purchase. Enter date, USD amount, category, US or Foreign,
          optional merchant and optional card used. Assign cards in Insights.
          This quick replay excludes cycle rewards, offers and annual fees.
        </p>
        <textarea
          aria-label="Purchase history"
          style={{ width: "100%", margin: "20px 0" }}
          rows={10}
          value={history}
          onChange={(e) => {
            edit(e.target.value);
            setResult([]);
          }}
        />
        <button disabled={replaying} onClick={run}>
          Run simulation
        </button>
        {error}
      </section>
      <section>
        <h2>Net rewards</h2>
        {replaying ? (
          <p role="status">Replaying purchases…</p>
        ) : (
          !result.length && (
            <p>
              Run the sample or enter your own purchases. Each strategy starts
              with unused quarterly caps.
            </p>
          )
        )}
        {result.map((r) => (
          <h2 key={r.name}>
            {r.name}
            <small>{money(r.net)}</small>
          </h2>
        ))}
      </section>
    </div>
  );
}
function App({ tour = false, toggle }: { tour?: boolean; toggle: () => void }) {
  const [history, edit] = useState(
    guest
      ? sampleHistory
      : "2026-01-04,150,Dining,US\n2026-01-10,1200,Groceries,US\n2026-02-01,600,Groceries,US\n2026-04-12,250,Travel,Foreign",
  );

  const [tab, switchTab] = useState("Calculator");
  const [p, set] = useState(initial),
    [allRows, show] = useState<Row[]>([]),
    [status, msg] = useState("Calculating…");
  const [filter, search] = useState("");
  const [catalog, setCatalog] = useState<Card[]>(guestCards);
  const [saved, setSaved] = useState<Saved[]>([]);
  const [name, rename] = useState("");
  const [version, rev] = useState(0);
  const [note, notify] = useState("");
  const [settings, change] = useState<Settings>({
    cards: guestCards.slice(0, 4).map((c) => c.name),
    restricted: false,
    billing: defaults,
    offers: [],
    values: {},
    limit: 4,
    new: false,
    opened: {},
  });
  const [samples, setSamples] = useState<Awaited<ReturnType<typeof examples>>>(
    [],
  );
  const values = settings.values;
  const save = (v: Record<string, number>) =>
    change({ ...settings, values: { ...values, ...v } });
  useEffect(() => {
    if (demo) {
      examples()
        .then((cs) => {
          setSamples(cs);
          change((s) => ({ ...s, cards: cs.slice(0, 4).map((c) => c.name) }));
        })
        .catch((e) => msg(String(e)));
      return;
    }
    if (!guest)
      api("cards")
        .then((cs: Card[]) => {
          setCatalog(cs);
          change((s) => ({
            ...s,
            cards: cs.slice(0, 4).map((c) => c.name),
            limit: 4,
          }));
        })
        .catch((e) => notify(String(e)));
    if (tour) {
      void request("/api/warm");
      return;
    }
    if (guest) {
      try {
        setSaved(JSON.parse(sessionStorage.getItem(walletKey) || "[]"));
      } catch {
        notify("Wallet saves require browser session storage.");
      }
      return;
    }
    api("wallets")
      .then(setSaved)
      .catch((e) => notify(String(e)));
  }, []);
  function load(w: Saved) {
    rename(w.name);
    rev(w.version);
    change({
      cards: w.cards,
      restricted: w.restricted ?? false,
      billing: { ...defaults, ...w.billing },
      offers: w.offers ?? [],
      values: Object.fromEntries(
        Object.entries(w.values).map(([k, v]) => [k, Number(v)]),
      ),
      limit: w.limit,
      new: w.new,
      opened: w.opened ?? {},
    });
    edit(
      w.history
        .map((r) =>
          [
            r.day,
            r.amount,
            r.category,
            r.foreign ? "Foreign" : "US",
            r.merchant,
            r.actual ?? "",
          ].join(","),
        )
        .join("\n"),
    );
    notify("Loaded " + w.name);
  }
  async function persist() {
    try {
      const draft = {
        ...settings,
        name: name.trim(),
        version,
        history: parse(history),
      };
      if (guest && !version && saved.some((w) => w.name === draft.name))
        throw Error("Choose a unique wallet name.");
      const w: Saved = guest
        ? await api("validate-wallet", { ...draft, version: version + 1 })
        : await api("wallets", draft, "PUT");
      const next = [...saved.filter((x) => x.name !== w.name), w];
      if (guest && !tour)
        sessionStorage.setItem(walletKey, JSON.stringify(next));
      setSaved(next);
      rename(w.name);
      rev(w.version);
      notify("Saved " + w.name + " · " + w.history.length + " purchases");
    } catch (e) {
      notify(String(e));
    }
  }

  const rows = allRows.filter((r) => settings.cards.includes(r.name));
  const modal = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    if (demo) {
      if (!samples.length) return;
      try {
        show(estimate(samples, p, values));
        msg("");
      } catch (e) {
        msg(String(e));
      }
      return;
    }
    if (guest) {
      try {
        const quick = quickQuote(
          p,
          values,
          settings.opened,
          settings.billing.grocery,
        );
        if (quick) {
          show(quick);
          msg("");
          return;
        }
      } catch (e) {
        msg(String(e));
        return;
      }
    }
    const controller = new AbortController();
    msg(guest ? "Starting the in-browser Python engine…" : "Calculating…");
    request("/api/compare", {
      method: "POST",
      signal: controller.signal,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ...p,
        opened: settings.opened,
        grocery: settings.billing.grocery,
        spent: p.spent || 0,
        valuations: values,
      }),
    })
      .then(async (res) => {
        if (!res.ok) {
          msg(
            res.status >= 500
              ? "Browser engine could not start. Reload and try again."
              : "Check the date and amounts. Use up to two decimal places and a positive purchase amount.",
          );
          return;
        }
        const data = await res.json();
        if (!controller.signal.aborted) {
          show(data);
          msg("");
        }
      })
      .catch(() => {
        if (!controller.signal.aborted)
          msg("Unable to reach the calculator. Reload to retry.");
      });
    return () => controller.abort();
  }, [p, values, settings.opened, settings.billing.grocery, samples]);
  return (
    <>
      <header>
        <nav>
          <Layers className="logo" size={32} strokeWidth={2.4} />
          CardIQ{" "}
          {demo ? (
            <div className="tabs">
              <a href={repo}>Source code ↗</a>
              <a href={repo + "/blob/main/validation/REPORT.md"}>
                Validation report ↗
              </a>
            </div>
          ) : (
            <div className="tabs">
              {[
                "Calculator",
                "My wallet",
                "Simulator",
                "Portfolio",
                "Insights",
                "Statements",
                "Travel",
              ].map((t) => (
                <button
                  className={tab === t ? "active" : ""}
                  aria-current={tab === t ? "page" : undefined}
                  key={t}
                  onClick={() => {
                    notify("");
                    switchTab(t);
                  }}
                >
                  {t}
                </button>
              ))}
            </div>
          )}
          <button
            disabled={!rows.length}
            onClick={() => modal.current?.showModal()}
          >
            <SlidersHorizontal />
            Point valuations
          </button>
        </nav>
      </header>
      <main>
        {tour ? (
          <Guide tab={tab} go={switchTab} finish={toggle} />
        ) : (
          guest && (
            <div className="guest">
              <button className="tour-start" onClick={toggle}>
                <Play size={15} fill="currentColor" />
                Quick tour
              </button>
              <b>Interactive demo</b>
              <div>Sample data · Wallets save in this tab.</div>
              <a href={repo} target="_blank" rel="noreferrer">
                Source ↗
              </a>
              <button
                onClick={() => {
                  if (
                    confirm(
                      "Reset sample purchases and clear this tab’s saved wallets?",
                    )
                  ) {
                    sessionStorage.removeItem(walletKey);
                    location.reload();
                  }
                }}
              >
                Reset demo
              </button>
            </div>
          )
        )}
        <h1>
          {tab === "Calculator"
            ? "Rewards calculator"
            : tab === "Portfolio"
              ? "Portfolio optimizer"
              : tab === "Travel"
                ? "Travel rewards"
                : tab === "Simulator"
                  ? "Spending simulator"
                  : tab === "Insights"
                    ? "Annual insights"
                    : tab === "Statements"
                      ? "Statement check"
                      : "My wallet"}
        </h1>
        <p>
          {
            {
              Statements:
                "Compare posted purchases with issuer-recorded rewards.",
              Insights:
                "Explore spending and compare card choices across one calendar year.",
              Calculator: demo
                ? "Try a sample wallet or compare all 30 cards. Estimates run in your browser."
                : "Find the best card for your next purchase.",
              Portfolio:
                "Compare annual returns after fees, credits and bonuses.",
              Travel:
                "Explore hypothetical redemption routes and point values.",
              Simulator: "Replay purchases against the cards in your wallet.",
              "My wallet": "Choose cards and save your purchase history.",
            }[tab]
          }
        </p>
        {tab === "Statements" ? (
          <StatementCheck
            cards={catalog}
            opened={settings.opened}
            billing={settings.billing}
          />
        ) : tab === "Insights" ? (
          <Insights settings={settings} history={history} edit={edit} />
        ) : tab === "My wallet" ? (
          <div className="grid">
            <section>
              <h2>Saved wallets</h2>
              <p>
                Save selected cards, valuations, portfolio settings and
                Simulator history{" "}
                {tour
                  ? "until this tour ends"
                  : guest
                    ? "in this browser tab"
                    : "locally"}
                . Loading replaces current inputs.
              </p>
              <label>
                Load wallet
                <span>
                  <select
                    value=""
                    onChange={(e) => load(saved[+e.target.value])}
                  >
                    <option value="" disabled>
                      Choose a wallet
                    </option>
                    {saved.map((w, i) => (
                      <option key={w.name} value={i}>
                        {w.name}
                      </option>
                    ))}
                  </select>
                </span>
              </label>
              <label>
                Wallet name
                <span>
                  <input
                    value={name}
                    maxLength={60}
                    onChange={(e) => {
                      rename(e.target.value);
                      rev(0);
                      notify("");
                    }}
                  />
                </span>
              </label>
              <button
                className="primary"
                disabled={!name.trim() || !settings.cards.length}
                onClick={persist}
              >
                {version ? "Update wallet" : "Save wallet"}
              </button>
              <p role="status">{note}</p>
              <Preferences settings={settings} change={change} />
              <label className="tick">
                <input
                  type="checkbox"
                  checked={settings.restricted}
                  onChange={(e) =>
                    change({ ...settings, restricted: e.target.checked })
                  }
                />
                Include student, secured and REI cards in acquisition
                suggestions
              </label>
              <h3>Cards to compare · {settings.cards.length} selected</h3>
              <label>
                Search cards
                <span>
                  <input
                    type="search"
                    placeholder="Issuer or card name"
                    value={filter}
                    onChange={(e) => search(e.target.value)}
                  />
                </span>
              </label>
              <p>
                Optional opening dates exclude earlier purchases and set welcome
                deadlines.
              </p>
              {catalog
                .filter((c) =>
                  c.name.toLowerCase().includes(filter.toLowerCase()),
                )
                .map((c) => (
                  <div key={c.name}>
                    <label className="tick" key={c.name}>
                      <input
                        type="checkbox"
                        checked={settings.cards.includes(c.name)}
                        disabled={
                          settings.cards.length === 1 &&
                          settings.cards.includes(c.name)
                        }
                        onChange={(e) => {
                          const cards = e.target.checked
                            ? [...settings.cards, c.name]
                            : settings.cards.filter((n) => n !== c.name);
                          change({
                            ...settings,
                            cards,
                            limit: Math.min(settings.limit, cards.length),
                          });
                        }}
                      />
                      {c.name}
                    </label>
                    {settings.cards.includes(c.name) && (
                      <span>
                        <input
                          type="date"
                          aria-label={c.name + " opening date"}
                          value={settings.opened[c.name] ?? ""}
                          onChange={(e) => {
                            const opened = { ...settings.opened };
                            if (e.target.value) opened[c.name] = e.target.value;
                            else delete opened[c.name];
                            change({ ...settings, opened });
                          }}
                        />
                      </span>
                    )}
                  </div>
                ))}
            </section>
            <WalletView filter={filter} />
          </div>
        ) : tab === "Portfolio" ? (
          <Planner
            key={JSON.stringify(settings)}
            settings={settings}
            history={history}
            change={change}
          />
        ) : tab === "Travel" ? (
          <Travel
            key={JSON.stringify(catalog.map((c) => values[c.name]))}
            cards={catalog}
            settings={settings}
            change={change}
          />
        ) : tab === "Simulator" ? (
          <Simulator
            grocery={settings.billing.grocery}
            opened={settings.opened}
            included={settings.cards}
            history={history}
            edit={edit}
            key={JSON.stringify(values)}
            values={values}
          />
        ) : (
          <div className="grid calculator">
            <section>
              <h2>
                <Calculator />
                Upcoming purchase
                <button
                  aria-label="Reset purchase"
                  title="Reset purchase"
                  onClick={() => set(initial)}
                >
                  <RotateCcw />
                </button>
              </h2>
              <label>
                Purchase amount
                <span className="amount">
                  $
                  <input
                    inputMode="decimal"
                    value={p.amount}
                    onChange={(e) => set({ ...p, amount: e.target.value })}
                    onBlur={() => {
                      if (/^\d+(\.\d{0,2})?$/.test(p.amount))
                        set({ ...p, amount: Number(p.amount).toFixed(2) });
                    }}
                  />
                  <small>USD</small>
                </span>
              </label>
              <label>
                Category
                <span>
                  <Utensils />
                  <select
                    value={p.category}
                    onChange={(e) =>
                      set({
                        ...p,
                        category: e.target.value,
                        mcc: "",
                        spent: "0",
                      })
                    }
                  >
                    {(demo ? choices : ["Auto", ...categories]).map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </select>
                  <ChevronDown />
                </span>
              </label>
              <label>
                Location
                <span>
                  <Globe2 />
                  <select
                    value={+p.foreign}
                    onChange={(e) =>
                      set({ ...p, foreign: e.target.value === "1" })
                    }
                  >
                    <option value="0">United States</option>
                    <option value="1">Outside the U.S.</option>
                  </select>
                  <ChevronDown />
                </span>
              </label>
              {demo ? (
                <label>
                  Compare cards
                  <span>
                    <Wallet />
                    <select
                      value={settings.cards.length}
                      onChange={(e) =>
                        change({
                          ...settings,
                          cards: samples
                            .slice(0, +e.target.value)
                            .map((c) => c.name),
                        })
                      }
                    >
                      <option value="4">Sample wallet · 4 cards</option>
                      <option value="30">All 30 cards</option>
                    </select>
                    <ChevronDown />
                  </span>
                </label>
              ) : (
                <label>
                  Purchase date
                  <span>
                    <CalendarDays />
                    <input
                      type="date"
                      value={p.day}
                      onChange={(e) => set({ ...p, day: e.target.value })}
                    />
                  </span>
                </label>
              )}
              {p.category === "Auto" && (
                <label>
                  Merchant category code
                  <span>
                    <input
                      placeholder="5812"
                      value={p.mcc}
                      maxLength={4}
                      onChange={(e) => set({ ...p, mcc: e.target.value })}
                    />
                  </span>
                  {rows[0]?.category} · {rows[0]?.source}
                </label>
              )}
              {!demo &&
                ["Groceries", "Online groceries", "Gas", "Auto"].includes(
                  p.category,
                ) && (
                  <label>
                    Merchant
                    <span>
                      <input
                        placeholder="e.g. Target"
                        value={p.merchant}
                        onChange={(e) =>
                          set({ ...p, merchant: e.target.value })
                        }
                      />
                    </span>
                  </label>
                )}
              {[
                "Gas",
                "Chase hotel",
                "Auto",
                "Groceries",
                "Online groceries",
                "Dining",
              ].includes(p.category) &&
                (!demo ||
                  samples.some(
                    (c) =>
                      settings.cards.includes(c.name) &&
                      c.rates[p.category]?.cap,
                  )) && (
                  <label>
                    {p.category === "Chase hotel"
                      ? "Credit already used this account year"
                      : "Prior qualifying spend per applicable cap"}
                    <span>
                      $
                      <input
                        inputMode="decimal"
                        value={p.spent}
                        onChange={(e) => set({ ...p, spent: e.target.value })}
                      />
                    </span>
                  </label>
                )}
              {demo ? (
                <p className="demo-note">
                  Eligible purchases only · Rates as of {snapshot}. Run the full
                  app for merchant exclusions, account settings and statement
                  checks.
                </p>
              ) : (
                <button
                  className="primary"
                  disabled={
                    !!status || !rows.length || p.merchant.includes(",")
                  }
                  onClick={() => {
                    const line = [
                      p.day,
                      p.amount,
                      rows[0].category,
                      p.foreign ? "Foreign" : "US",
                      p.merchant,
                    ].join(",");
                    edit(history.trim() ? history.trim() + "\n" + line : line);
                    switchTab("Simulator");
                  }}
                >
                  Add to simulator
                </button>
              )}
              {p.merchant.includes(",") && (
                <p>Remove commas from the merchant before adding.</p>
              )}
            </section>
            <section>
              <h2>
                <Wallet />
                Card comparison <small>{rows.length} cards</small>
              </h2>
              {p.foreign && (
                <p>
                  Freedom Unlimited assumes 3%. Other estimated fees are flagged
                  in the full app.
                </p>
              )}
              {p.category === "Rent" && (
                <p>
                  Bilt housing points require billing-cycle data and are
                  excluded.
                </p>
              )}
              {!status && !rows.length && (
                <p>No selected card is open on this date.</p>
              )}
              {status ? (
                <p role="status">{status}</p>
              ) : (
                rows.map((r, i) => {
                  const best = r.net === rows[0].net;
                  const suffix = r.cash ? "%" : "×";
                  return (
                    <details
                      key={r.name}
                      open={(tour && i === 0) || undefined}
                      className={best ? "best" : "choice"}
                    >
                      <summary>
                        <div
                          className={"art " + r.name.split(" ")[1]}
                          aria-hidden="true"
                        >
                          <b>
                            {r.name.startsWith("Bilt")
                              ? "BILT"
                              : r.name.startsWith("Chase")
                                ? "CHASE"
                                : r.name.split(" ")[0].toUpperCase()}
                          </b>
                          <i />
                        </div>
                        <div>
                          {best && (
                            <strong>
                              <Trophy />
                              Best value
                            </strong>
                          )}
                          <b>{r.name}</b>
                          <p>
                            {r.rate}
                            {suffix}
                            {r.split ? " / " + r.base + suffix : ""}{" "}
                            {r.rewardLabel ?? (r.cash ? "cash back" : "points")}
                          </p>
                        </div>
                        <aside>
                          {money(r.net)}
                          <p>
                            {(r.net / Number(p.amount)).toFixed(2)}%{" "}
                            {r.cash ? "cash back" : "estimated return"}
                          </p>
                        </aside>
                        <ChevronRight />
                      </summary>
                      <article>
                        {r.reason}
                        <br />
                        {r.cash
                          ? (r.rewardLabel ?? "Cash back")
                          : r.units + " points × " + r.cpp + "¢"}{" "}
                        = {money(r.net + r.fee - r.credit)}{" "}
                        {r.credit > 0 &&
                          " + " + money(r.credit) + " hotel credit"}{" "}
                        · Fees {money(r.fee)}
                        <br />
                        {money(rows[0].net - r.net)} below best value
                      </article>
                    </details>
                  );
                })
              )}
              {!status && rows.length > 1 && rows[0].net > rows[1].net && (
                <p className="advantage">
                  <Trophy size={17} />
                  <b>{money(rows[0].net - rows[1].net)} more</b> than your next
                  best card
                </p>
              )}
            </section>
          </div>
        )}
        <footer>
          <Info />
          Estimated values. Check eligibility and current terms with your
          issuer.
        </footer>
      </main>
      <dialog ref={modal}>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            save(
              Object.fromEntries(
                Array.from(new FormData(e.currentTarget), ([k, v]) => [
                  k,
                  Number(v),
                ]),
              ),
            );
            modal.current?.close();
          }}
        >
          <h2>Point valuations</h2>
          <p>Enter your estimated value in cents per point.</p>
          {rows
            .filter((r) => !r.cash)
            .map((r) => (
              <label key={r.name + r.cpp}>
                {r.name}
                <span>
                  <input
                    name={r.name}
                    type="number"
                    required
                    min=".01"
                    max="100"
                    step=".01"
                    defaultValue={r.cpp}
                  />
                  ¢
                </span>
              </label>
            ))}
          <div className="actions">
            <button
              type="button"
              onClick={() => {
                modal.current?.close();
                modal.current?.querySelector("form")?.reset();
              }}
            >
              Cancel
            </button>
            <button>Apply values</button>
          </div>
        </form>
      </dialog>
    </>
  );
}
function Workspace() {
  const [tour, setTour] = useState(
    () => guest && new URLSearchParams(location.search).get("tour") === "1",
  );
  const start = React.useCallback(() => setTour(true), []);
  const end = React.useCallback(() => {
    if (new URLSearchParams(location.search).has("tour")) {
      const url = new URL(location.href);
      url.searchParams.delete("tour");
      window.history.replaceState(null, "", url);
    }
    setTour(false);
    requestAnimationFrame(() =>
      document.querySelector<HTMLButtonElement>(".tour-start")?.focus(),
    );
  }, []);
  return (
    <>
      <div hidden={tour}>
        <App toggle={start} />
      </div>
      {tour && (
        <TourMode.Provider value={true}>
          <div className="touring">
            <App tour toggle={end} />
          </div>
        </TourMode.Provider>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<Workspace />);
