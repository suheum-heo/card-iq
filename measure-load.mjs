import { chromium } from "playwright";
const browser = await chromium.launch({ channel: "chrome" });
try {
  for (let n = 0; n < 3; n++) {
    const page = await browser.newPage();
    const c = await page.context().newCDPSession(page);
    await c.send("Network.enable");
    await c.send("Network.setCacheDisabled", { cacheDisabled: true });
    await page.goto(
      process.argv[2] || "https://suheum-heo.github.io/card-iq/",
      { waitUntil: "commit" },
    );
    await page.waitForFunction(
      () =>
        document.querySelector(".best aside")?.textContent.includes("$9.00"),
      null,
      { timeout: 45000 },
    );
    console.log(
      await page.evaluate(() => Math.round(performance.now())),
      "ms",
      page.workers().length,
      "workers at first result",
    );
    await page.close();
  }
} finally {
  await browser.close();
}
