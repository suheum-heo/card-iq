// The hosted build never reads or writes the local app's wallet endpoints.
export const guest = (import.meta as any).env.MODE === "guest";
export const walletKey = "cardiq.guest.wallets.v1";
export const sampleHistory = `2026-01-02,1850,Rent,US,Juniper Apartments,Bilt Blue
2026-01-12,285.42,Groceries,US,Maple Market,Chase Sapphire Preferred
2026-01-18,94.50,Dining,US,Olive Cafe,Chase Freedom Unlimited
2026-01-25,195,Other,US,Studio Supply,Bilt Blue
2026-02-12,140,Gas,US,Lake Fuel,Chase Freedom Unlimited
2026-03-04,760,Travel,Foreign,Coastal Rail,Chase Sapphire Preferred
2026-04-10,350,Chase hotel,US,Chase Travel,Chase Freedom Unlimited
2026-05-18,68.80,Drugstores,US,Grove Pharmacy,Chase Sapphire Preferred
2026-06-11,265,Online groceries,US,Farm Delivery,Chase Freedom Unlimited
2026-07-09,690,Gas,US,West Fuel,U.S. Bank Altitude Connect
2026-08-23,540,Gas,US,West Fuel,U.S. Bank Altitude Connect
2026-09-14,225,Dining,Foreign,Bistro Verde,Chase Sapphire Preferred
2026-10-19,215,Entertainment,US,City Theatre,Chase Freedom Unlimited
2026-11-13,420,Groceries,US,Maple Market,U.S. Bank Altitude Connect
2026-12-18,895,Chase Travel,US,Chase Travel,Chase Sapphire Preferred`;
export const sampleBank = `Transaction Date,Description,Category,Type,Amount
01/02/2026,Juniper Apartments,Rent,Sale,-1850
01/12/2026,Maple Market,Groceries,Sale,-285.42
01/18/2026,Olive Cafe,Dining,Sale,-94.50
01/20/2026,Payment,,Payment,400`;

let worker: Worker | undefined;
let sequence = 0;
const pending = new Map<number, (r: Response) => void>();
export function request(
  path: string,
  options: RequestInit = {},
): Promise<Response> {
  if (!guest) return fetch(path, options);
  if (path === "/api/cards") return Promise.resolve(Response.json(guestCards));
  if (!worker) {
    worker = new Worker("./worker.js");
    worker.onmessage = ({ data: { id, result } }) => {
      const [status, data] = JSON.parse(result);
      pending.get(id)?.(Response.json(data, { status }));
      pending.delete(id);
    };
    worker.onerror = () => {
      for (const resolve of pending.values())
        resolve(
          Response.json(
            { detail: "Browser worker failed to load." },
            { status: 500 },
          ),
        );
      pending.clear();
      worker = undefined;
    };
  }
  const id = ++sequence;
  return new Promise((resolve, reject) => {
    pending.set(id, resolve);
    options.signal?.addEventListener(
      "abort",
      () => {
        pending.delete(id);
        reject(new Error("Cancelled"));
      },
      { once: true },
    );
    worker!.postMessage({ id, path: path.slice(5), body: options.body || "" });
  });
}

import catalog from "./cards.json";
import { estimate } from "./demo";
type Rule = {
  category: string;
  rate: number;
  since?: string;
  through?: string;
  after?: number;
  cap?: number;
  quarter?: number;
};
export const guestCards = guest ? catalog : [];
// Keep the common calculator path independent of the WebAssembly runtime.
// Classification, hotel credits and account elections stay in Python.
export function quickQuote(
  p: {
    day: string;
    category: string;
    merchant: string;
    amount: string;
    spent: string;
    foreign: boolean;
  },
  values: Record<string, number>,
  opened: Record<string, string>,
  grocery: boolean,
) {
  if (
    !guest ||
    grocery ||
    p.merchant ||
    ["Auto", "Chase hotel"].includes(p.category) ||
    !/^([1-9]\d{3})-\d\d-\d\d$/.test(p.day)
  )
    return null;
  const cards = guestCards
    .filter((c) => !opened[c.name] || opened[c.name] <= p.day)
    .map((c) => {
      const rule: Rule | undefined = c.rules.find(
        (r: Rule) =>
          r.category === p.category &&
          (!r.since || p.day >= r.since) &&
          (!r.quarter ||
            r.quarter === Math.ceil(Number(p.day.slice(5, 7)) / 3)),
      );
      const rate =
        rule?.through && p.day > rule.through
          ? rule.after!
          : (rule?.rate ?? c.base);
      return {
        ...c,
        cash: !!c.cash,
        rates: { [p.category]: { rate, cap: rule?.cap ?? null } },
        matched: !!rule,
      };
    });
  const matched = new Set(cards.filter((c) => c.matched).map((c) => c.name));
  return estimate(cards, p, values).map((row) => ({
    ...row,
    reason: matched.has(row.name) ? row.reason : "Base rate",
    source: "Entered category",
  }));
}
