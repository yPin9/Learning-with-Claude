// 注意力：刪掉一列之後，游標底下換成了什麼？錯誤訊息離使用者正在看的地方多遠？
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const srv = await start();
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1000, height: 700 } });

await page.goto(srv.url + "/mine.html");
await page.waitForSelector("#rows tr");
const titles = () => page.locator("#rows tr td:first-child").allTextContents();
const b = await page.locator("#rows tr").first().locator(".icon").nth(1).boundingBox();
const [x, y] = [b.x + b.width / 2, b.y + b.height / 2];
console.log("[同一個位置按兩次 ✕]");
console.log(`  開始：${(await titles()).join("、")}`);
for (let i = 1; i <= 2; i++) {
  const n = (await titles()).length;
  await page.mouse.click(x, y);
  await page.waitForFunction((k) => document.querySelectorAll("#rows tr").length < k, n);
  const under = await page.evaluate(([px, py]) => document.elementFromPoint(px, py)?.closest("button")?.textContent ?? "空白處", [x, y]);
  console.log(`  第 ${i} 次之後：${(await titles()).join("、") || "（空的）"}；游標底下是「${under}」`);
}

await page.goto(srv.url + "/book.html");
for (const k of ["title", "date", "start", "end", "attendees", "dept", "ext", "cost", "purpose"]) await page.fill(`[name=${k}]`, "1");
const filled = () => page.locator("form input").evaluateAll((e) => e.filter((i) => i.value).length);
const before = await filled();
await page.click("#submit");
const m = await page.locator("#msg").boundingBox(), first = await page.locator("[name=title]").boundingBox();
const [role, live] = [await page.getAttribute("#msg", "role"), await page.getAttribute("#msg", "aria-live")];
console.log("[送出失敗的那一刻]");
console.log(`  有內容的欄位 ${before} → ${await filled()}，同時訊息區變成「${await page.textContent("#msg")}」`);
console.log(`  訊息在第一欄下方 ${Math.round(m.y - first.y)} px；role=${role}、aria-live=${live}`);
await browser.close();
await srv.close();
