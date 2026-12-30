// Public calculator subset. Rates are exported from the Python engine at build time.
export const demo = (import.meta as any).env.MODE === "portfolio";
export const repo = "https://github.com/suheum-heo/card-iq";
export const snapshot = "2026-12-29";
export const choices = [
  "Dining",
  "Groceries",
  "Gas",
  "Travel",
  "Drugstores",
  "Streaming",
  "Entertainment",
  "Other",
];
type Example = {
  name: string;
  cash: boolean;
  cpp: number;
  base: number;
  fee: number;
  rewardLabel?: string;
  rates: Record<string, { rate: number; cap: number | null }>;
};
export async function examples(): Promise<Example[]> {
  const res = await fetch("./examples.json");
  if (!res.ok) throw Error("Unable to load sample cards.");
  return res.json();
}
export function estimate(
  cards: Example[],
  p: { amount: string; category: string; foreign: boolean; spent: string },
  values: Record<string, number>,
) {
  const cents = (v: string) => Math.round(Number(v) * 100);
  const amount = cents(p.amount),
    spent = cents(p.spent);
  if (
    ![p.amount, p.spent || "0"].every((v) => /^\d+(\.\d{0,2})?$/.test(v)) ||
    !amount ||
    amount > 1000000000 ||
    spent > 1000000000
  )
    throw Error(
      "Enter a positive purchase amount and nonnegative spending, up to $10 million with two decimal places.",
    );
  return cards
    .map((c) => {
      const { rate, cap } = c.rates[p.category];
      const eligible =
        cap == null ? amount : Math.min(amount, Math.max(0, cap * 100 - spent));
      const units100 =
        eligible * Math.round(rate * 100) +
        (amount - eligible) * Math.round(c.base * 100);
      const cpp = c.cash ? 1 : (values[c.name] ?? c.cpp);
      const fee = p.foreign ? Math.round((amount * c.fee) / 100) : 0;
      return {
        ...c,
        category: p.category,
        rate: eligible ? rate : c.base,
        cpp,
        fee,
        units: units100 / 10000,
        credit: 0,
        net: Math.round((units100 * Math.round(cpp * 100)) / 1000000) - fee,
        split: eligible > 0 && eligible < amount,
        reason: cap
          ? "$" +
            (eligible / 100).toFixed(2) +
            " eligible under $" +
            cap +
            " cap"
          : p.category,
        source: "Sample category",
      };
    })
    .sort((a, b) => b.net - a.net);
}
