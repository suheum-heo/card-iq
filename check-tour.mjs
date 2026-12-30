import { chromium } from "playwright";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "chrome" });
try {
  for (const width of [1360, 375]) {
    const page = await browser.newPage({ viewport: { width, height: 860 } });
    const errors = [];
    page.on("pageerror", (e) => errors.push(String(e)));
    page.on("console", (m) => {
      if (m.type() === "error") console.log(m.text().slice(-250));
    });
    page.setDefaultTimeout(30000);
    await page.goto(process.argv[2] || "http://127.0.0.1:8140/");
    await page.waitForSelector(".best");
    await page.getByLabel("Purchase amount").fill("72");
    await page.waitForFunction(() =>
      document.querySelector(".best aside")?.textContent.includes("$4.32"),
    );
    assert.equal(page.workers().length, 0);
    await page.getByRole("button", { name: "Quick tour" }).click();
    const view = page.locator(".touring");
    const click = (name) =>
      view.getByRole("button", { name, exact: true }).click();
    const verify = async (i, label) => {
      console.log(i, label);
      await view.getByText("Sample tour · " + i + " of 7").waitFor();
      await view.getByText(label).first().waitFor();
      assert.equal(await page.evaluate(() => document.body.scrollWidth), width);
    };
    await verify(1, "Rewards calculator");
    await page.screenshot({ path: "/tmp/guide-" + width + ".png" });
    await view.getByLabel("Category").selectOption("Gas");
    await view.getByText("4× points").first().waitFor();
    await click("Next");
    await verify(2, "Saved wallets");
    await click("Back");
    await verify(1, "Rewards calculator");
    await click("Next");
    await click("Next");
    await verify(3, "Net rewards");
    await view.getByText("Best at each purchase").waitFor();
    await click("Next");
    await verify(4, "Purchase allocation");
    await click("Next");
    await verify(5, "Missed value");
    await click("Next");
    await verify(6, "2 matched · 1 mismatch · 1 unchecked");
    await click("Next");
    await verify(7, "Direct redemption");
    await click("Finish tour");
    await page.getByRole("button", { name: "Quick tour" }).waitFor();
    assert.equal(
      await page.getByLabel("Purchase amount").inputValue(),
      "72.00",
    );
    await page.getByRole("button", { name: "Quick tour" }).click();
    await page.keyboard.press("Escape");
    await page.getByRole("button", { name: "Quick tour" }).waitFor();
    const entry = new URL(page.url());
    entry.searchParams.set("tour", "1");
    await page.goto(entry.href);
    await verify(1, "Rewards calculator");
    await click("Exit tour");
    await page.getByRole("button", { name: "Quick tour" }).waitFor();
    assert.equal(new URL(page.url()).searchParams.has("tour"), false);
    assert.deepEqual(errors, []);
    console.log("Tour passed", width);
    await page.close();
  }
} finally {
  await browser.close();
}
