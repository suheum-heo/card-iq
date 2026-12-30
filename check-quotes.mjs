import assert from "node:assert/strict";
import { build } from "esbuild";
import { execFileSync } from "node:child_process";
const { outputFiles } = await build({
  entryPoints: ["guest.ts"],
  bundle: true,
  format: "esm",
  write: false,
  define: { "import.meta.env.MODE": '"guest"' },
});
const { quickQuote, guestCards } = await import(
  "data:text/javascript;base64," +
    Buffer.from(outputFiles[0].contents).toString("base64")
);
const cases = [];
const categories = new Set([
  "Other",
  ...guestCards.flatMap((c) => c.rules.map((r) => r.category)),
]);
categories.delete("Chase hotel");
const values = { "Chase Sapphire Preferred": 1.67, "Bilt Blue": 1.33 };
for (const category of categories) {
  for (const [day, amount, spent, foreign] of [
    ["2026-01-05", "150", "0", false],
    ["2026-12-30", "323.45", "990.33", true],
    ["2027-01-03", "51.25", "16000", false],
    ["2026-10-05", "0.01", "0", true],
  ]) {
    cases.push({
      category,
      amount,
      spent,
      foreign,
      day,
      merchant: "",
      valuations: values,
    });
  }
}
const expected = JSON.parse(
  execFileSync(
    ".venv/bin/python",
    [
      "-c",
      `from app import Purchase,compare
import json,sys
print(json.dumps([[[r[k] for k in ("name","net","units","rate","fee","split")] for r in compare(Purchase(**p))] for p in json.load(sys.stdin)]))`,
    ],
    { input: JSON.stringify(cases), encoding: "utf8" },
  ),
);
cases.forEach((p, i) =>
  assert.deepEqual(
    quickQuote(p, values, {}, false).map(
      ({ name, net, units, rate, fee, split }) => [
        name,
        net,
        units,
        rate,
        fee,
        split,
      ],
    ),
    expected[i],
    p.category + " " + p.day,
  ),
);
for (const category of ["Auto", "Chase hotel"])
  assert.equal(quickQuote({ ...cases[0], category }, values, {}, false), null);
console.log(
  "Calculator parity passed",
  cases.length * guestCards.length,
  "card comparisons",
);
