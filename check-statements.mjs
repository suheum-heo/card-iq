import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "chrome" });
try {
  const page = await browser.newPage({ viewport: { width: 375, height: 820 } });
  page.setDefaultTimeout(4500);
  const click = (name) =>
    page.getByRole("button", { name, exact: true }).click();
  await page.goto(process.env.CARDIQ_URL ?? "http://127.0.0.1:8134");
  await click("Statements");
  await click("Load synthetic example");
  await click("Check rewards");
  await page.getByText("2 matched · 1 mismatch · 1 unchecked").waitFor();
  assert.equal(await page.evaluate(() => document.body.scrollWidth), 375);
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    click("Export report"),
  ]);
  const stream = await download.createReadStream();
  let text = "";
  for await (const chunk of stream) text += chunk;
  const report = JSON.parse(text);
  assert.equal(report.demo, true);
  assert.equal(report.scenarios.length, 9);
  await page.getByText("Compare rounding methods").click();
  await page.getByText("Ties to even · category").waitFor();
  assert.equal(await page.evaluate(() => document.body.scrollWidth), 375);
  assert.equal(report.total, 151);
  assert.equal(report.rows[2].difference, -24);
  await click("Clear statement");
  await page.getByLabel("Purchase CSV").setInputFiles({
    name: "p.csv",
    mimeType: "text/csv",
    buffer: Buffer.from("Date,Amount,ID,Category\n2026-12-02,45,x,Dining"),
  });
  await page.getByLabel("Separate rewards CSV").setInputFiles({
    name: "r.csv",
    mimeType: "text/csv",
    buffer: Buffer.from("ID,Points\nx,135"),
  });
  await click("Check rewards");
  await page.getByText("1 matched · 0 mismatches · 0 unchecked").waitFor();
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.screenshot({ path: "/tmp/ciq-audit.png" });
  for (const [card, category, reward] of [
    ["REI Co-op Mastercard", "REI", 5],
    ["Capital One Savor", "Capital One Entertainment", 8],
    ["Capital One Savor", "Entertainment", 3],
  ]) {
    await click("Clear statement");
    await page
      .locator(".audit form select")
      .first()
      .selectOption({ label: card });
    await page
      .getByLabel("Paste or edit rows")
      .fill(
        "Post Date,Amount,Category,Rewards\n2026-10-12,100," +
          category +
          "," +
          reward,
      );
    await click("Check rewards");
    await page.getByText("1 matched · 0 mismatches · 0 unchecked").waitFor();
    if (card.startsWith("REI"))
      await page
        .getByText("REI Co-op Mastercard · REI reward dollars")
        .waitFor();
  }
  await click("Clear statement");
  await page
    .locator(".audit form select")
    .first()
    .selectOption({ label: "Chase Freedom Unlimited" });
  await page
    .getByLabel("Use Ultimate Rewards points", { exact: false })
    .check();
  await page
    .getByLabel("Paste or edit rows")
    .fill(
      "Date,ID,Type,Original ID,Category,Amount,Points\n2026-12-03,a,Sale,,Dining,20,60\n2026-12-04,b,Refund,a,,-10,-30",
    );
  await click("Check rewards");
  await page
    .getByText("Chase Freedom Unlimited · Ultimate Rewards points")
    .waitFor();
  await page.getByText("Refund details", { exact: true }).click();
  await page.getByText(/Estimated reversal before rounding -30/).waitFor();
  await page.setViewportSize({ width: 375, height: 820 });
  await page.getByText("My wallet", { exact: true }).click();
  await page.getByText("Bilt billing cycle", { exact: true }).click();
  await page.getByLabel("Flexible Bilt Cash").check();
  await click("Add dated award");
  await page.getByLabel("Earned on").fill("2026-02-07");
  await page.getByLabel("Remaining ($)").fill("30");
  await page.getByLabel("Bilt Blue opening date").fill("2026-09-10");
  await click("Statements");
  await page
    .locator(".audit form select")
    .first()
    .selectOption({ label: "Bilt Blue" });
  await page
    .getByLabel("Paste or edit rows")
    .fill(
      "Date,ID,Type,Original ID,Category,Amount\n2027-02-27,a,Sale,,Rent,1000\n2027-03-01,b,Refund,a,,-500",
    );
  await page.getByText("Calculation settings", { exact: true }).click();
  await page.locator('[name="partial"]').selectOption("proportional");
  await click("Check rewards");
  await page.getByText(/15.00 forfeited because/).waitFor();
  await page.getByText("Refund details", { exact: true }).click();
  await page.getByText(/original expiry 2027-02-28/).waitFor();
  assert.equal(await page.evaluate(() => document.body.scrollWidth), 375);
  console.log("Statement UI passed");
} finally {
  await browser.close();
}
