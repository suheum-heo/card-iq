import { chromium } from "playwright";
const browser = await chromium.launch({ channel: "chrome" });
const page = await browser.newPage();
// Keep the save/reload test independent of the developer's wallet database.
const wallets = new Map();
await page.route("**/api/wallets", async (route) => {
  const request = route.request();
  if (request.method() === "GET")
    return route.fulfill({ json: [...wallets.values()] });
  if (request.method() !== "PUT") return route.abort();
  const data = request.postDataJSON();
  const saved = { ...data, version: (data.version ?? 0) + 1 };
  wallets.set(data.name, saved);
  await route.fulfill({ json: saved });
});
await page.goto(process.env.CARDIQ_URL ?? "http://127.0.0.1:8134");
await page.waitForSelector(".best", { timeout: 3000 });
await page.screenshot({ path: "/tmp/cardiq.png" });
await page.setViewportSize({ width: 375, height: 800 });
console.log(await page.evaluate(() => document.body.scrollWidth));
await page.getByText("My wallet", { exact: true }).click();
await page.waitForSelector("article:visible", { timeout: 4000 });
await page.getByText("Simulator", { exact: true }).click();
await page.getByText("Run simulation").click();
await page.getByText("Best at each purchase").waitFor({ timeout: 3000 });
const history = page.getByLabel("Purchase history");
await history.fill("2026-01-01,99,Gas,US");
await page.getByText("Point valuations", { exact: true }).first().click();
await page.locator("dialog input").first().fill("3");
await page.getByText("Apply values").click();
if (!(await history.inputValue()).includes("99,Gas"))
  throw Error("History lost");
page.setDefaultTimeout(6000);
const tab = (name) => page.getByRole("button", { name, exact: true }).click();
await tab("Portfolio");
await tab("Optimize portfolio");
await page.getByText("Purchase allocation").waitFor();
await tab("Travel");
await tab("Compare redemptions");
await page.getByText("Direct redemption").waitFor();
await tab("My wallet");
const name = "Test-" + Date.now();
console.log(name);
const opening = page.getByLabel("Bilt Blue opening date");
await opening.fill("2025-03-01");
await page.getByLabel("Wallet name").fill(name);
await tab("Save wallet");
await page.getByText("Saved " + name, { exact: false }).waitFor();
await page.reload();
await tab("My wallet");
await page.getByLabel("Load wallet").selectOption({ label: name });
if ((await opening.inputValue()) !== "2025-03-01")
  throw Error("Date restore failed");
await tab("Simulator");
if (!(await history.inputValue()).includes("99,Gas"))
  throw Error("Failed restore");
await page.getByText("Import bank CSV").click();
await page.locator("input[type=file]").setInputFiles({
  name: "sample.csv",
  mimeType: "text/csv",
  buffer: Buffer.from(
    'Transaction Date,Description,Category,Type,Amount\n12/01/2026,"Lunch, Inc",Food & Drink,Sale,-18.50\n12/02/2026,Payment,,Payment,20',
  ),
});
await tab("Preview import");
await page.getByText(/1 purchase · 1 skipped/).waitFor();
if (!(await history.inputValue()).includes("99,Gas"))
  throw Error("Preview replaced history");
await tab("Replace simulator history");
if (!(await history.inputValue()).includes("18.50,Dining,US,Lunch Inc"))
  throw Error("CSV import failed");
await tab("Insights");
await page
  .getByLabel("Set all purchases to")
  .selectOption({ label: "Bilt Blue" });
await tab("Analyze year");
await page.getByText("Missed value").waitFor();
await page.screenshot({ path: "/tmp/insights.png", fullPage: true });
await tab("My wallet");
await page.getByLabel("Search cards").fill("aeroplan");
await page.getByText("Aeroplan Card", { exact: true }).last().waitFor();
await page.getByText("Account offers (0)").click();
await page.getByLabel("First day").fill("2026-01-01");
await page.getByLabel("Last day").fill("2026-12-31");
await page.getByLabel("One-time value").fill("50");
await tab("Add offer");
await page.getByText("Account offers (1)").waitFor();
console.log("Passed", name);
await browser.close();
