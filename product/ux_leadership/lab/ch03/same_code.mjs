// 六種不同的填錯方式，看畫面說什麼、事件紀錄（只存代碼）留下什麼、伺服器其實知道什麼。
import { chromium } from "playwright";
import { start } from "../app/server.mjs";
const srv = await start({ latency: 0 });
const browser = await chromium.launch();
const page = await browser.newPage();
let api = null;
page.on("response", async (r) => { if (r.request().method() === "POST" && r.url().endsWith("/api/bookings")) api = r.json(); });
const cases = {
  "日期寫成 2026-12-07": { date: "2026-12-07" }, "漏填分機": { ext: "" }, "沒選會議室": { room: null },
  "結束早於開始": { start: "11:00", end: "10:00" }, "訂到晚上九點": { start: "19:00", end: "21:00" }, "一次訂五小時": { start: "09:00", end: "14:00" },
};
for (const [what, over] of Object.entries(cases)) {
  api = null;
  await page.goto(srv.url + "/book.html");
  const v = { room: "taipei", title: "測試", date: "2026/12/07", start: "10:00", end: "11:00", attendees: "3", dept: "D1", ext: "101", cost: "C1", purpose: "討論", ...over };
  if (v.room) { await page.click("#room"); await page.click(`#room li[data-v="${v.room}"]`); }
  for (const [k, x] of Object.entries(v)) if (k !== "room") await page.fill(`[name=${k}]`, x);
  await page.click("#submit");
  await page.waitForFunction(() => document.querySelector("#msg").textContent);
  const seen = await page.textContent("#msg");
  const b = await api;
  console.log(`${what}\n    畫面：${seen}　事件紀錄：${seen.match(/E-\d+/)[0]}　伺服器知道：${b ? `${b.field} 違反 ${b.rule}` : "（前端就擋下，沒有送到伺服器）"}`);
}
await browser.close();
await srv.close();
