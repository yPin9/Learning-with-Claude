// 劇透：答案表以外、作者重現過的問題。每一條都實際操作一次，印出看到的結果。
import { chromium } from "playwright";
import { start } from "../app/server.mjs";
const srv = await start({ latency: 0 }), browser = await chromium.launch(), page = await browser.newPage({ viewport: { width: 1000, height: 700 } });
const go = (p) => page.goto(srv.url + p, { waitUntil: "networkidle" });
const say = (id, bad, note) => { console.log(`${id} ${bad ? "重現" : "沒重現"}  ${note}`); if (!bad) process.exitCode = 1; };

await go("/rooms.html"); await page.fill("#q", "視訊"); await page.waitForTimeout(500);
const [cards, text] = await page.evaluate(() => [document.querySelectorAll(".card").length, document.querySelector("#list").textContent]);
say("O-1", cards === 0 && !text, `搜尋「視訊」：${cards} 張卡片，畫面文字「${text}」`);
await go("/mine.html"); await page.waitForSelector("#rows tr"); await page.locator("#rows tr").first().locator("button").first().click(); await page.waitForURL("**/book.html");
const title = await page.inputValue("[name=title]");
say("O-2", title === "", `按「週會」的 ✎：到了 ${new URL(page.url()).pathname}，主旨欄是「${title}」`);
await page.setViewportSize({ width: 320, height: 640 }); await go("/rooms.html");
const w = await page.evaluate(() => document.documentElement.scrollWidth);
say("O-3", w > 320, `320 px 寬的視窗，會議室頁內容寬 ${w} px`);
await page.setViewportSize({ width: 1000, height: 700 });
const alt = await page.locator("img:not([alt])").count(), label = await page.locator("#q").evaluate((e) => e.labels.length);
say("O-4", alt > 0 && label === 0, `會議室頁：${alt} 張圖沒有 alt，搜尋框的 label ${label} 個`);
const titles = new Set(); for (const p of ["/", "/rooms.html", "/book.html", "/mine.html", "/upgrade.html"]) { await go(p); titles.add(await page.title()); }
say("O-5", titles.size === 1, `五個頁面的瀏覽器標題：${[...titles].join("、")}`);
await go("/upgrade.html"); const before = await page.content(); let sent = 0; page.on("request", () => sent++); await page.click("#yes"); await page.waitForTimeout(500);
say("O-6", before === (await page.content()) && sent === 0, `按「立即升級」：送出 ${sent} 個請求，畫面沒有變化`);
await go("/book.html"); await page.click("#submit");
const live = await page.locator("#msg").evaluate((e) => [e.textContent, e.closest("[role=alert],[role=status],[aria-live]") !== null]);
say("O-7", live[0] && !live[1], `錯誤訊息「${live[0]}」出現了，但沒有宣告成會通知報讀軟體的區域`);
await browser.close(); await srv.close();
