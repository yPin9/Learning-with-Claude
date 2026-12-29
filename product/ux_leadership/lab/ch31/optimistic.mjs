// 樂觀更新：先說成功，再等後端。用同一個時段衝突，看三個時間點的畫面各說什麼。
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const browser = await chromium.launch();
const TAKEN = { room: "taipei", title: "客戶會議", date: "2026-12-03", start: "10:00", end: "11:00", owner: "alice" }; // 週會已經在這個時段
const FREE = { ...TAKEN, date: "2026-12-07" };
async function run(label, body, optimistic) {
  const srv = await start({ latency: 800 }), page = await browser.newPage();
  await page.goto(srv.url + "/book.html");
  const seen = await page.evaluate(async ([body, optimistic]) => {
    let text = optimistic ? "訂好了" : "正在訂…";
    const at = [100, 500, 1500].map((ms) => new Promise((r) => setTimeout(() => r(text), ms)));
    fetch("/api/bookings", { method: "POST", body: JSON.stringify(body) }).then((r) => { text = r.ok ? "訂好了" : optimistic ? "抱歉，其實沒訂到" : "這個時段有人訂了"; });
    return Promise.all(at);
  }, [body, optimistic]);
  console.log(`${label}｜${seen.join("｜")}`);
  await page.close(); await srv.close();
}
console.log("做法與情況｜0.1 秒｜0.5 秒｜1.5 秒");
await run("等後端，訂得到", FREE, false);
await run("等後端，時段被占", TAKEN, false);
await run("樂觀，訂得到", FREE, true);
await run("樂觀，時段被占", TAKEN, true);
await browser.close();
