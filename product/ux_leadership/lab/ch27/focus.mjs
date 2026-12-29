// 用鍵盤從首頁內文的連結走到訂房表單，比較換頁之後瀏覽器停在哪裡、按返回會怎樣、斷網能不能切頁。
import path from "node:path";
import { chromium } from "playwright";
import { startBff } from "./bff.mjs";
import { start } from "../app/server.mjs";

const srv = await startBff({ publicDir: path.join(import.meta.dirname, "public") });
const browser = await chromium.launch();
const active = (p) => p.evaluate(() => { const e = document.activeElement; return e === document.body ? "<body>（沒有焦點）" : `<${e.tagName.toLowerCase()}> ${e.name || e.textContent}`; });
const modes = { "多頁 MPA": "/mpa-home.html", "SPA，忘了管": "/spa.html", "SPA，補上": "/spa.html?fix=1" };

for (const [name, url] of Object.entries(modes)) {
  const ctx = await browser.newContext();
  const page = await ctx.newPage();
  await page.goto(srv.url + url);
  await page.locator("nav a").nth(1).focus();
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => document.querySelector("h1").textContent === "會議室");
  const nav = await active(page);
  await page.goto("about:blank");
  await page.goto(srv.url + url);
  const link = page.locator("main a");
  await link.focus();
  await page.keyboard.press("Enter");
  await page.waitForSelector("main input");
  const focus = await active(page), title = await page.title();
  await page.keyboard.press("Tab");
  const next = await active(page);
  await page.fill("[name=title]", "客戶會議");
  await page.evaluate(() => { window.mark = 1; });
  await page.locator("nav a").nth(1).click();
  await page.waitForFunction(() => document.querySelector("h1").textContent === "會議室");
  await page.goBack();
  await page.waitForTimeout(200);
  const back = page.url() === "about:blank" ? "離開了整個系統" : await page.evaluate(() => `${document.querySelector("h1").textContent}，主旨欄「${document.querySelector("[name=title]")?.value ?? "沒有這一欄"}」${window.mark ? "" : "（頁面重新載入）"}`);
  const p2 = await ctx.newPage();
  await p2.goto(srv.url + url);
  await ctx.setOffline(true);
  await p2.locator("nav a").nth(1).click().catch(() => {});
  await p2.waitForTimeout(200);
  const off = await p2.evaluate(() => document.querySelector("h1")?.textContent ?? "").catch(() => "");
  console.log(`[${name}]`);
  console.log(`  從導覽列換頁後，焦點 ${nav}`);
  console.log(`  從內文連結換頁後，焦點 ${focus}；分頁標題「${title}」；再按一次 Tab 到 ${next}`);
  console.log(`  填了主旨、切到會議室、按返回 → ${back}`);
  console.log(`  斷網後點「會議室」→ ${off === "會議室" ? "看得到會議室頁" : "瀏覽器的離線錯誤頁"}`);
  await ctx.close();
}

// 現行 app 也是多頁，但每個檔案都帶 cache-control: no-store，選會議室又是自製的 <div>
const app = await start({ latency: 0 });
const page = await browser.newPage();
await page.goto(app.url + "/book.html");
await page.click("#room");
await page.click('#room li[data-v="tokyo"]');
await page.fill("[name=title]", "客戶會議");
await page.evaluate(() => { window.mark = 1; });
await page.goto(app.url + "/rooms.html");
await page.goBack();
const [title, room, mark] = await page.evaluate(() => [document.querySelector("[name=title]").value, document.querySelector("#room span").textContent, window.mark]);
console.log(`[現行 app] 選了 Tokyo、填了主旨、切走再按返回 → 主旨「${title}」、會議室「${room}」（${mark ? "整頁從記憶體還原" : "頁面重新載入"}）`);
await app.close();
await browser.close();
await srv.close();
