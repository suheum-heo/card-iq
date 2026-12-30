import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "chrome" });
try {
  const page = await browser.newPage({
    viewport: { width: 1440, height: 950 },
  });
  page.setDefaultTimeout(6000);
  const leaks = [];
  page.on("request", (req) => {
    if (req.url().includes("/api/")) leaks.push(req.url());
  });
  await page.goto(process.argv[2] || "http://127.0.0.1:8138/");
  await page.waitForSelector(".best");
  assert.match(
    await page.locator(".best aside").first().innerText(),
    /\$9\.00/,
  );
  await page.screenshot({ path: "/tmp/ciqdesk.png", fullPage: true });
  await page.getByLabel("Compare cards").selectOption("30");
  assert.equal(await page.locator(".calculator details").count(), 30);
  await page.getByLabel("Category").selectOption("Gas");
  await page.getByLabel("Purchase amount").fill("200");
  await page.getByLabel("Prior qualifying").fill("990");
  await page.getByText("Point valuations", { exact: true }).first().click();
  await page.getByText("Apply values").click();
  await page.getByLabel("Reset purchase").click();
  await page.getByLabel("Compare cards").selectOption("4");
  for (const width of [1152, 1024, 768, 390, 320]) {
    await page.setViewportSize({ width, height: 1550 });
    assert.equal(await page.evaluate(() => document.body.scrollWidth), width);
    if (width === 390)
      await page.screenshot({ path: "/tmp/ciqmobile.png", fullPage: true });
  }
  assert.deepEqual(leaks, []);
  console.log("Demo passed");
} finally {
  await browser.close();
}
