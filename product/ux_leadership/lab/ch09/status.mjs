// UX-02 修正前後：送出後多久有反應？連按兩次會怎樣？網路斷了會怎樣？
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ch09-"));
fs.cpSync("app/public", tmp, { recursive: true });
fs.cpSync("ch09/public", tmp, { recursive: true });
const browser = await chromium.launch();

async function fill(page) {
  await page.click("#room"); await page.click('#room li[data-v="taipei"]');
  const v = { title: "測試", date: "2026/12/07", start: "10:00", end: "11:00", attendees: "3", dept: "D1", ext: "101", cost: "C1", purpose: "討論" };
  for (const [k, x] of Object.entries(v)) await page.fill(`[name=${k}]`, x);
}
async function run(label, publicDir) {
  const srv = await start({ publicDir, latency: 800 });
  const page = await browser.newPage();
  let posts = 0;
  page.on("request", (r) => { if (r.method() === "POST" && r.url().endsWith("/api/bookings")) posts++; });
  const mine = async () => (await (await page.request.get(srv.url + "/api/bookings?owner=alice")).json()).filter((b) => b.date === "2026-12-07").length;
  console.log(`[${label}]`);

  await page.goto(srv.url + "/book.html");
  await fill(page);
  await page.evaluate(() => {
    const t0 = { at: 0 };
    document.querySelector("#submit").addEventListener("click", () => { t0.at = performance.now(); }, { capture: true, once: true });
    new MutationObserver(() => { window.first ??= performance.now() - t0.at; }).observe(document.querySelector("main"), { childList: true, subtree: true, characterData: true, attributes: true });
  });
  await page.click("#submit");
  await page.waitForTimeout(150);
  console.log(`  送出後 150 ms：按鈕「${await page.textContent("#submit")}」，訊息「${await page.textContent("#msg")}」`);
  const b = await page.locator("#submit").boundingBox();
  await page.mouse.click(b.x + b.width / 2, b.y + b.height / 2); // 又按一次。page.click 會等 aria-disabled 解除才按，真人不會等
  await page.waitForTimeout(1800);
  const first = await page.evaluate(() => window.first);
  console.log(`  第一次有反應：${first < 100 ? "100 ms 以內" : `約 ${(first / 1000).toFixed(1)} 秒後`}`);
  console.log(`  連按兩次：送出 ${posts} 個請求，實際訂到 ${await mine()} 筆，最後的訊息「${await page.textContent("#msg")}」`);

  await page.goto(srv.url + "/book.html");
  await page.route("**/api/bookings", (r) => r.abort());
  await fill(page);
  await page.click("#submit");
  await page.waitForTimeout(500);
  console.log(`  網路中斷：訊息「${await page.textContent("#msg")}」，主旨欄「${await page.inputValue("[name=title]")}」`);
  await page.close();
  await srv.close();
}
await run("現行版", "app/public");
await run("加上送出中狀態", tmp);
await browser.close();
fs.rmSync(tmp, { recursive: true, force: true });
