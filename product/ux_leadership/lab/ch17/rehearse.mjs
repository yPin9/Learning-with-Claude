// 試跑：確認受測版本的四個任務都走得完、印出正確結果，並示範兩位受測者之間忘了重設會怎樣。
// 用法：node ch17/rehearse.mjs [--public ch13/public]
import path from "node:path";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";
const i = process.argv.indexOf("--public");
const srv = await start({ publicDir: path.resolve(i > 0 ? process.argv[i + 1] : "ch13/public"), latency: 800 });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1000, height: 800 } });
const list = async (q) => (await page.request.get(`${srv.url}/api/bookings?${q}`)).json();
const reset = () => page.request.post(srv.url + "/api/reset");
async function book(v) {
  await page.goto(srv.url + "/book.html");
  await page.selectOption("#room", v.room);
  for (const k of ["title", "date", "start", "end"]) await page.fill(`#${k}`, v[k]);
  const done = page.waitForResponse((r) => r.url().endsWith("/api/bookings") && r.request().method() === "POST");
  await page.click("#submit");
  const status = (await done).status();
  await page.waitForFunction(() => document.querySelector("#submit").getAttribute("aria-disabled") === "false");
  const err = (await page.locator(".err").allTextContents()).filter(Boolean).join(" ");
  return `${status} ${err || await page.textContent("#msg")}`;
}
const monday = { room: "taipei", title: "週會", date: "12/7", start: "10:00", end: "11:00" };

await reset();
await page.goto(srv.url + "/rooms.html");
await page.waitForSelector(".card");
console.log(`T1 看得到的資料：${(await page.locator(".card p").allTextContents()).map((t) => t.replaceAll("　", " ")).join("｜")}`);
console.log(`T2 訂下週一 10:00：${await book(monday)}`);
console.log(`T3 訂明天 14:00 的 Tokyo：${await book({ room: "tokyo", title: "客戶會議", date: "明天", start: "14:00", end: "15:00" })}`);
console.log(`T3 改成 16:00：${await book({ room: "tokyo", title: "客戶會議", date: "明天", start: "16:00", end: "17:00" })}`);
await page.goto(srv.url + "/mine.html");
await page.waitForSelector("#rows tr");
await page.locator("#rows tr", { hasText: "設計評審" }).getByRole("button").click();
console.log(`T4 取消設計評審：${await page.textContent("#msg")}`);
await page.goto(srv.url + "/"); // 離開頁面才真的送出取消
await page.waitForTimeout(300);
console.log(`T4 後端還有設計評審：${(await list("owner=alice")).some((b) => b.title === "設計評審") ? "有" : "沒有"}`);
console.log(`[忘了重設，換下一位] T2 訂下週一 10:00：${await book(monday)}`);
await reset();
console.log(`[重設之後] T2 訂下週一 10:00：${await book(monday)}`);
await browser.close();
await srv.close();
