import { TourMode, useSample } from "./Tour";
import { request, guest } from "./guest";
import React, { useState } from "react";
type Card = { name: string; cash?: boolean; rewardLabel?: string };
type CheckRow = {
  line: number;
  day: string;
  merchant: string;
  category: string;
  amount: number;
  reason: string;
  notes: string[];
  expected: number;
  observed: number | null;
  difference: number | null;
};
type Report = {
  rows: CheckRow[];
  unit: string;
  total: number;
  rounding_status: string;
  aggregate: number;
  components: number;
  separate: number | null;
  cash_replay: null | {
    cash_debits: number;
    balance: number;
    earned: number;
    redeemed: number;
    undated: number;
    forfeited: number;
    through: string;
    partial: string;
    lots: string;
    payments: { line: number; points: number; manual: boolean }[];
  };
  adjustments: {
    cash_debit?: number;
    cash_lots?: { expires: string | null; cents: number; forfeited: boolean }[];
    original: string;
    refund: string;
    posted: string;
    amount: number;
    reversed: number | null;
    credit_reversed: number;
    recorded: number | null;
  }[];
  scenarios: {
    method: string;
    scope: string;
    matched: number | null;
    total: number;
    difference: number | null;
  }[];
  method: string;
  step: string;
  refunds: number;
  recorded: number | null;
  difference: number | null;
  restored_cash: number;
  expired: number;
  housing: number;
  credits: number;
  checked: number;
  matched: number;
  observed: number;
  comparable: number;
  unlinked: number;
  skipped: Record<string, number>;
};
const header = "Date,Transaction ID,Description,Category,MCC,Amount,Rewards";
const sample =
  header +
  "\n2026-10-03,A,Cafe,Dining,5812,20,60\n2026-10-05,B,Market,Groceries,5411,35,35\n2026-10-06,C,Takeout,Dining,5814,12,12\n2026-10-08,D,Transit,Travel,,10,";
function download(text: string, name: string) {
  const url = URL.createObjectURL(
    new Blob([text], { type: "text/plain;charset=utf-8" }),
  );
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
const usd = (n: number) =>
  n.toLocaleString("en-US", { style: "currency", currency: "USD" });
export function StatementCheck({
  cards,
  opened,
  billing,
}: {
  cards: Card[];
  opened: Record<string, string>;
  billing: object;
}) {
  const [selected, choose] = useState(cards[0]?.name || "");
  const tour = React.useContext(TourMode);
  const form = React.useRef<HTMLFormElement>(null);
  useSample(() => form.current?.requestSubmit(), cards.length > 0);
  const [purchases, edit] = useState(tour ? sample : "");
  const [rewards, link] = useState("");
  const [report, show] = useState<Report>();
  const [notice, msg] = useState("");
  const [busy, wait] = useState(false);
  const [filter, setFilter] = useState("all");
  const [points, setPoints] = useState(false);
  const [demo, setDemo] = useState(tour);
  const card = cards.find((c) => c.name === selected) ?? cards[0];
  if (!card) return <section>Loading catalog…</section>;
  const freedom = card.name === "Chase Freedom Unlimited";
  const usePoints = freedom && points;
  const fmt = (n: number | null) =>
    n === null
      ? "—"
      : card.cash && !usePoints
        ? usd(n)
        : n.toLocaleString("en-US", { maximumFractionDigits: 4 });
  function reset() {
    show(undefined);
    msg("");
    setFilter("all");
  }
  async function read(file: File | undefined, write: (v: string) => void) {
    reset();
    write("");
    if (!file) return;
    if (write === edit) setDemo(false);
    if (file.size > 3000000) {
      msg("Choose a CSV smaller than 3 MB.");
      return;
    }
    try {
      wait(true);
      write(await file.text());
    } catch {
      msg("Could not read this file.");
    } finally {
      wait(false);
    }
  }
  async function run(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fields = new FormData(e.currentTarget);
    reset();
    wait(true);
    try {
      const res = await request("/api/reconcile", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          card: card.name,
          opened: demo ? null : opened[card.name],
          billing,
          purchases,
          rewards,
          negative: fields.get("sign") === "negative",
          prior: fields.get("prior") || 0,
          freedom_points: usePoints,
          partial: fields.get("partial") || "review",
          lots: fields.get("lots") || "latest",
          adjustment: fields.get("adjustment") || "review",
          method: fields.get("method") || "nearest",
          rounding: fields.get("rounding") || "whole",
          recorded: fields.get("total") || null,
        }),
      });
      const data = await res.json();
      if (!res.ok)
        throw Error(
          typeof data.detail === "string"
            ? data.detail
            : "Check the file and reward amounts.",
        );
      show(data);
      if (!tour)
        requestAnimationFrame(() =>
          document
            .querySelector(".audit-results")
            ?.scrollIntoView({ block: "start" }),
        );
    } catch (error) {
      msg(String(error));
    } finally {
      wait(false);
    }
  }
  return (
    <div className="grid audit">
      <section>
        <h2>Statement inputs</h2>
        <p>
          One card, up to 62 days between postings.{" "}
          {guest
            ? "Use fictional records only. Checks run in this browser."
            : "Remove account numbers and personal identifiers. These files stay local and aren’t saved to your wallet."}
        </p>
        <form ref={form} key={String(demo)} onSubmit={run} onChange={reset}>
          <fieldset disabled={busy}>
            <label>
              Card
              <span>
                <select
                  value={card.name}
                  onChange={(e) => choose(e.target.value)}
                >
                  {cards.map((c) => (
                    <option key={c.name}>{c.name}</option>
                  ))}
                </select>
              </span>
            </label>
            {card.name.startsWith("Bilt") && (
              <p>
                Uses My wallet cycle settings. Include every eligible purchase
                and enter housing as Rent. Compare housing in the period total.
              </p>
            )}
            <label>
              Purchase CSV
              <input
                type="file"
                accept=".csv,text/csv"
                onChange={(e) => read(e.target.files?.[0], edit)}
              />
            </label>
            <label>
              Paste or edit rows
              <textarea
                required
                spellCheck={false}
                placeholder={header}
                rows={5}
                value={purchases}
                onChange={(e) => edit(e.target.value)}
              />
            </label>
            <button
              type="button"
              onClick={() => download(header + "\n", "cardiq-purchases.csv")}
            >
              Download template
            </button>
            <label>
              Purchase signs
              <span>
                <select name="sign">
                  <option value="positive">Positive purchases or Debit</option>
                  <option value="negative">Negative purchases</option>
                </select>
              </span>
            </label>
            <label>
              Separate rewards CSV (optional)
              <input
                type="file"
                accept=".csv,text/csv"
                onChange={(e) => read(e.target.files?.[0], link)}
              />
            </label>
            <p>
              Use Transaction ID and Rewards, or a unique date, merchant and
              purchase amount with Rewards. Supply each reward once.
            </p>
            {freedom && (
              <label className="tick">
                <input
                  type="checkbox"
                  checked={points}
                  onChange={(e) => setPoints(e.target.checked)}
                />
                Use Ultimate Rewards points for all reward entries ($1 = 100
                points)
              </label>
            )}
            <label>
              Statement earnings (
              {usePoints
                ? "Ultimate Rewards points"
                : (card.rewardLabel ?? (card.cash ? "USD" : "points or miles"))}
              )
              <span>
                <input
                  name="total"
                  type="number"
                  step=".0001"
                  min="0"
                  placeholder="Optional total earned"
                />
              </span>
            </label>
            <p>
              Exclude welcome offers, statement credits, adjustments and
              redemptions.
            </p>
            <details>
              <summary>Calculation settings</summary>
              {card.name.startsWith("Bilt") && (
                <>
                  <label>
                    Partial Bilt housing returns
                    <span>
                      <select name="partial">
                        <option value="review">Require review</option>
                        <option value="proportional">
                          Reverse proportionally
                        </option>
                        <option value="remaining">
                          Keep points up to net rent
                        </option>
                      </select>
                    </span>
                  </label>
                  <label>
                    Cash to return first
                    <span>
                      <select name="lots">
                        <option value="latest">Latest expiration first</option>
                        <option value="earliest">
                          Earliest expiration first
                        </option>
                      </select>
                    </span>
                  </label>
                  <p>
                    These are estimates for partial returns. Proportional
                    reversals round cumulative points to the nearest whole
                    point. Net rent keeps as many original points as the
                    remaining whole dollars allow.
                  </p>
                </>
              )}
              <label>
                Rounding method
                <span>
                  <select name="method">
                    <option value="nearest">Nearest, ties up</option>
                    <option value="even">Nearest, ties to even</option>
                    <option value="truncate">Drop remainder</option>
                  </select>
                </span>
              </label>
              <label>
                Cap and hotel credit refunds
                <span>
                  <select name="adjustment">
                    <option value="review">Require review</option>
                    <option value="posted">Restore when refund posts</option>
                    <option value="restate">
                      Recalculate from original sale
                    </option>
                  </select>
                </span>
              </label>
              <p>
                Both estimates reverse the last dollars of a purchase first.
                Actual issuer treatment may differ.
              </p>
              {(!card.cash || usePoints) && (
                <label>
                  Point rounding
                  <span>
                    <select name="rounding">
                      <option value="whole">Whole points</option>
                      <option value="hundredths">Two decimals</option>
                      <option value="exact">Four decimals</option>
                    </select>
                  </span>
                </label>
              )}
              <label>
                Cap spend or hotel credit already used ($)
                <span>
                  <input
                    type="number"
                    min="0"
                    step=".01"
                    name="prior"
                    defaultValue="0"
                  />
                </span>
              </label>
              <p>
                Enter usage before this statement within the same cap period.
                Opening date comes from My wallet.
              </p>
            </details>
            <button className="primary">Check rewards</button>
            {notice && <p role="alert">{notice}</p>}
          </fieldset>
        </form>
        <button
          disabled={busy}
          onClick={() => {
            reset();
            setPoints(false);
            edit("");
            link("");
            setDemo(false);
            choose(cards[0].name);
            const f = form.current;
            f?.reset();
          }}
        >
          Clear statement
        </button>
      </section>
      <section className="audit-results">
        <h2>Reward comparison</h2>
        {demo && <p className="cycle">Synthetic example · No issuer records</p>}
        {!report ? (
          <>
            <p>
              Compare the rewards printed on your statement with CardIQ’s
              calculation. Blank rewards stay unverified. Enter zero only when
              the issuer recorded zero.
            </p>
            <h3>Accepted columns</h3>
            <p>
              Use Date or Post Date, Amount or Debit, Description, Category or
              MCC, and optional Rewards. Cash back is in dollars. Dates use
              YYYY-MM-DD or MM/DD/YYYY. For a linked return, give both rows
              unique Transaction IDs. Set Type to Refund on the return and add
              Original Transaction ID. Enter reversed rewards as negative.
              Select a scenario for capped purchases or hotel credits. Include
              both complete cycles for Bilt returns across cycles. Flexible Bilt
              Cash uses the maximum available by default. Enter Bilt Cash
              Redeemed in dollars on Rent rows to override, including zero.
              Choose a partial return scenario in Calculation settings. For
              everyday refunds in flexible mode, supply Bilt Cash Reversed in
              positive dollars or zero. The model debits the original expiration
              month.
            </p>
            {!purchases && !rewards && (
              <button
                className="primary"
                disabled={busy}
                onClick={() => {
                  reset();
                  choose("Chase Sapphire Preferred");
                  setDemo(true);
                  edit(sample);
                }}
              >
                Load synthetic example
              </button>
            )}
          </>
        ) : (
          <>
            <p>
              {card.name} · {report.unit}
            </p>
            <div className="line">
              Expected earnings<b>{fmt(report.total)}</b>
            </div>
            <div className="line">
              Statement earnings<b>{fmt(report.recorded)}</b>
            </div>
            <div className="line">
              Recorded minus expected<b>{fmt(report.difference)}</b>
            </div>
            {report.aggregate !== report.total && (
              <p>
                Rounding once at period end gives {fmt(report.aggregate)}. The
                main estimate rounds each purchase.
              </p>
            )}
            <details>
              <summary>Compare rounding methods</summary>
              <p>{report.rounding_status}</p>
              {freedom && (
                <p>
                  <a
                    href="https://creditcards.chase.com/cash-back-credit-cards/freedom/unlimited"
                    target="_blank"
                    rel="noreferrer"
                  >
                    Chase
                  </a>{" "}
                  tracks $1 cash back as 100 Ultimate Rewards points.
                </p>
              )}
              <p>
                Estimates at increments of {report.step} {report.unit}. A
                matching total alone cannot establish issuer policy. Housing is
                added separately.
              </p>
              <p>
                Rounding base and bonus separately gives{" "}
                {fmt(report.components)}.{" "}
                {report.separate !== null && report.refunds > 0 && (
                  <>
                    Rounding purchases and refunds separately gives{" "}
                    {fmt(report.separate)}.
                  </>
                )}
              </p>
              {report.scenarios.map((item) => (
                <div className="line" key={item.method + item.scope}>
                  <span>
                    {
                      {
                        nearest: "Nearest, ties up",
                        even: "Ties to even",
                        truncate: "Drop remainder",
                      }[item.method]
                    }{" "}
                    · {item.scope}{" "}
                    {item.matched !== null && report.checked > 0 && (
                      <small>
                        ({item.matched}/{report.checked} matched)
                      </small>
                    )}
                  </span>
                  <b>
                    {fmt(item.total)}
                    {item.difference === 0 ? " ✓" : ""}
                  </b>
                </div>
              ))}
            </details>
            {!!report.refunds && (
              <p>
                {report.refunds} linked refunds applied to original purchases.
                Amounts show net spend.
              </p>
            )}
            {report.adjustments.length > 0 && (
              <details>
                <summary>Refund details</summary>
                {report.adjustments.map((a) => (
                  <p key={a.refund}>
                    {a.posted} · {a.refund} → {a.original} · {usd(a.amount)}{" "}
                    returned
                    <br />
                    {a.reversed === null ? (
                      "Housing reversal included in cycle totals"
                    ) : (
                      <>
                        Estimated reversal before rounding{" "}
                        {(-a.reversed).toLocaleString("en-US", {
                          maximumFractionDigits: 6,
                        })}
                      </>
                    )}{" "}
                    · Recorded {fmt(a.recorded)}
                    {a.cash_debit !== undefined && (
                      <> · {usd(a.cash_debit / 100)} entered cash reversal</>
                    )}
                    {a.cash_lots?.map((l) => (
                      <React.Fragment key={l.expires ?? "undated"}>
                        <br />
                        {usd(l.cents / 100)}{" "}
                        {l.forfeited ? "forfeited" : "restored"} ·{" "}
                        {l.expires ? "original expiry " + l.expires : "undated"}
                      </React.Fragment>
                    ))}
                    {a.credit_reversed > 0 && (
                      <> · {usd(a.credit_reversed)} hotel credit reversed</>
                    )}
                  </p>
                ))}
              </details>
            )}
            {!!report.credits && (
              <p>
                {usd(report.credits / 100)} in modeled hotel credits excluded
                from earnings.
              </p>
            )}
            {report.cash_replay && (
              <details open>
                <summary>
                  Bilt Cash through {report.cash_replay.through}
                </summary>
                <p>
                  {usd(report.cash_replay.earned / 100)} earned ·{" "}
                  {usd(report.cash_replay.redeemed / 100)} redeemed ·{" "}
                  {usd(report.cash_replay.balance / 100)} remaining
                </p>
                {report.cash_replay.cash_debits > 0 && (
                  <p>
                    {usd(report.cash_replay.cash_debits / 100)} in entered
                    everyday reversals.
                  </p>
                )}
                {report.cash_replay.forfeited > 0 && (
                  <p>
                    {usd(report.cash_replay.forfeited / 100)} forfeited because
                    the original awards expired before the refund.
                  </p>
                )}
                {report.cash_replay.undated > 0 && (
                  <p>
                    Undated opening cash is used last and has no modeled expiry.
                  </p>
                )}
                {report.cash_replay.partial !== "review" && (
                  <p>
                    Partial return estimate ·{" "}
                    {report.cash_replay.partial === "remaining"
                      ? "net rent"
                      : "proportional"}{" "}
                    · {report.cash_replay.lots} expiry first
                  </p>
                )}
                {report.cash_replay.payments.map((p) => (
                  <div key={p.line}>
                    Line {p.line} · {p.points} points before returns ·{" "}
                    {p.manual ? "entered" : "maximum"} redemption
                  </div>
                ))}
                <p>
                  <a
                    href="https://www.bilt.com/terms/bilt-cash"
                    target="_blank"
                    rel="noreferrer"
                  >
                    Bilt Cash expiration terms
                  </a>
                </p>
              </details>
            )}
            {!!report.restored_cash && (
              <p>
                {usd(report.restored_cash / 100)} Bilt Cash restored on returned
                housing payments.
              </p>
            )}
            {!!report.expired && (
              <p>
                {usd(report.expired / 100)} Bilt Cash expired through cycle
                close.
              </p>
            )}
            {!!report.housing && (
              <p>Includes {report.housing} housing points at cycle level.</p>
            )}
            <h3>Purchase coverage</h3>
            <p>
              {report.matched} matched · {report.checked - report.matched}{" "}
              {report.checked - report.matched === 1
                ? "mismatch"
                : "mismatches"}{" "}
              · {report.rows.length - report.checked} unchecked
            </p>
            {report.checked > 0 && (
              <p>
                On checked rows, the issuer recorded {fmt(report.observed)}{" "}
                against {fmt(report.comparable)} expected.
              </p>
            )}
            {!report.checked && report.recorded === null && (
              <p role="alert">
                Estimate only. Supply recorded rewards for a comparison.
              </p>
            )}
            {report.unlinked > 0 && (
              <p role="alert">
                {report.unlinked} unmatched reward rows excluded.
              </p>
            )}
            {Object.keys(report.skipped).length > 0 && (
              <p role="alert">
                Excluded{" "}
                {Object.entries(report.skipped)
                  .map(([k, n]) => n + " " + k)
                  .join(", ")}
                . Refunds and adjustments may affect totals.
              </p>
            )}
            <button
              className="primary"
              onClick={() =>
                download(
                  JSON.stringify({ card: card.name, demo, ...report }, null, 2),
                  "cardiq-comparison.json",
                )
              }
            >
              Export report
            </button>
            <label>
              Show purchases
              <span>
                <select
                  value={filter}
                  onChange={(e) => setFilter(e.target.value)}
                >
                  <option value="all">All purchases</option>
                  <option value="issues">Differences</option>
                  <option value="missing">Unchecked</option>
                </select>
              </span>
            </label>
            {report.rows
              .filter(
                (r) =>
                  filter === "all" ||
                  (filter === "issues"
                    ? !!r.difference
                    : r.difference === null),
              )
              .map((r) => (
                <details open={!!r.difference} key={r.line}>
                  <summary>
                    <b>
                      {r.merchant || r.category} · {usd(r.amount)}
                    </b>
                    <small>
                      {r.difference === null
                        ? "Unchecked"
                        : r.difference === 0
                          ? "Match"
                          : "Δ " + fmt(r.difference)}
                    </small>
                  </summary>
                  <article>
                    {r.day} · Line {r.line} · {r.category} · {r.reason}
                    <br />
                    Expected {fmt(r.expected)} · Recorded {fmt(r.observed)}
                    {r.notes.map((n) => (
                      <p key={n}>{n}</p>
                    ))}
                  </article>
                </details>
              ))}
          </>
        )}
      </section>
    </div>
  );
}
