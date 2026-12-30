import { chromium } from "playwright";
import { execFileSync } from "node:child_process";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "chrome" });
try {
  const page = await browser.newPage();
  page.on("console", (m) => {
    if (m.type() === "error") console.log(m.text().slice(-600));
  });
  page.on("pageerror", (e) => console.log(String(e).slice(-500)));
  page.setDefaultTimeout(15000);
  const url = process.argv[2] || "http://127.0.0.1:8140/";
  const leaks = [];
  page.on("request", (r) => {
    if (r.method() !== "GET" || r.url().includes("/api/")) leaks.push(r.url());
  });
  await page.goto(url);
  await page.waitForSelector(".best", { timeout: 25000 });
  assert.match(
    await page.locator(".best aside").first().innerText(),
    /\$9\.00/,
  );
  for (const [card, label] of [
    ["Chase Sapphire Preferred", "6.00% estimated return"],
    ["Chase Freedom Unlimited", "3.00% cash back"],
  ]) {
    const rate = page
      .locator(".calculator summary")
      .filter({ hasText: card })
      .locator("aside p");
    assert.equal(await rate.textContent(), label);
  }
  await page.screenshot({ path: "/tmp/cardiq-guest.png", fullPage: true });
  console.log(
    "Calculator",
    await page.locator(".best aside").first().innerText(),
  );
  const tab = (name) => page.getByRole("button", { name, exact: true }).click();
  await tab("Simulator");
  await tab("Run simulation");
  await page.getByText("Best at each purchase").waitFor();
  await tab("Travel");
  await tab("Compare redemptions");
  await page.getByText("Direct redemption").waitFor();
  console.log("Simulator, travel passed");
  await tab("Portfolio");
  await tab("Optimize portfolio");
  await page.getByText("Purchase allocation").waitFor();
  console.log(
    "Portfolio passed",
    await page.locator("section").last().locator("h2").nth(1).innerText(),
  );
  await tab("Insights");
  await tab("Analyze year");
  await page.getByText("Missed value").waitFor({ timeout: 30000 });
  console.log("Insights passed");
  await tab("Statements");
  await tab("Load synthetic example");
  await tab("Check rewards");
  await page.getByText("2 matched · 1 mismatch · 1 unchecked").waitFor();
  console.log("Statements passed");
  await tab("My wallet");
  await page.getByText("Source check snapshot", { exact: true }).click();
  const reviews = page
    .locator("p.cycle")
    .filter({ hasText: "Manually reviewed" });
  await reviews.nth(2).waitFor();
  assert.equal(await reviews.count(), 3);
  await page.getByText("Source check snapshot", { exact: true }).click();
  await page.getByLabel("Wallet name").fill("Fictional");
  await tab("Save wallet");
  await page.getByText("Saved Fictional", { exact: false }).waitFor();
  await page.reload();
  await page.waitForSelector(".best");
  await tab("My wallet");
  await page.getByLabel("Load wallet").selectOption({ label: "Fictional" });
  const second = await browser.newPage({
    viewport: { width: 375, height: 812 },
  });
  await second.goto(url);
  await second.waitForSelector(".best");
  await second.getByRole("button", { name: "My wallet", exact: true }).click();
  assert.equal(
    await second.getByLabel("Load wallet").locator("option").count(),
    1,
  );
  assert.equal(await second.evaluate(() => document.body.scrollWidth), 375);
  await second.close();
  page.once("dialog", (d) => d.accept());
  await tab("Reset demo");
  await page.waitForSelector(".best");
  await tab("My wallet");
  assert.equal(
    await page.getByLabel("Load wallet").locator("option").count(),
    1,
  );
  console.log("Wallet isolation, reset and mobile layout passed");
  const cases = JSON.parse(
    execFileSync(
      "python3",
      [
        "-c",
        'import json,csv;print(json.dumps(list(csv.DictReader(open("validation/results.csv")))))',
      ],
      { encoding: "utf8" },
    ),
  );
  const totals = await page.evaluate(async (rows) => {
    const w = new Worker("./worker.js");
    try {
      const data = [];
      for (const row of rows) {
        const [status, res] = await new Promise((resolve, reject) => {
          w.onerror = () => reject(Error("worker failed"));
          w.onmessage = (e) => resolve(JSON.parse(e.data.result));
          w.postMessage({
            id: 1,
            path: "reconcile",
            body: JSON.stringify({
              card: row.Card,
              purchases:
                "Date,Category,Amount\n2026-10-12," + row.Category + ",100",
            }),
          });
        });
        if (status !== 200) throw Error(res.detail);
        data.push(res.total);
      }
      return data;
    } finally {
      w.terminate();
    }
  }, cases);
  assert.deepEqual(
    totals,
    cases.map((c) => Number(c.Expected)),
  );
  assert.deepEqual(leaks, []);
  console.log(
    totals.length,
    "public cases passed in browser, no API or POST requests",
  );
} catch (e) {
  console.log((await page.locator("main").innerText()).slice(-450));
  throw e;
} finally {
  await browser.close();
}
