// 流程圖和真的產品一致嗎？把 old.json 的每一條線在瀏覽器裡走一次。
import fs from "node:fs";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const { start: first, states } = JSON.parse(fs.readFileSync(new URL("./flows/old.json", import.meta.url), "utf8"));
const browser = await chromium.launch();
let page, reply;

const fill = async (over = {}) => {
  await page.click("#room"); await page.click('#room li[data-v="taipei"]');
  const v = { title: "測試", date: "2026/12/07", start: "10:00", end: "11:00", attendees: "3", dept: "D1", ext: "101", cost: "C1", purpose: "討論", ...over };
  for (const [k, x] of Object.entries(v)) await page.fill(`[name=${k}]`, x);
};
// 走進「等待」時，要先決定後端會回什麼，所以由下一條線的名字決定填什麼。
const INPUT = { 201: {}, 400: { end: "09:00" }, 409: { date: "2026/12/03" }, 斷線: {} };
const send = async () => {
  await fill(INPUT[reply ?? 201]);
  if (reply === "斷線") await page.route("**/api/bookings", (r) => r.abort());
  await page.click("#submit");
};
const act = {
  "打開「作業」選單": () => page.locator("nav .menu", { hasText: "作業" }).hover(),
  "點「登記作業」": () => page.click('nav a[href="/book.html"]'),
  "填好 11 欄送出": send, "漏填一欄就送出": async () => { await fill({ ext: "" }); await page.click("#submit"); },
};
const text = () => page.textContent("#msg");
const title = () => page.inputValue("[name=title]");
const until = async (check) => { // 最多等 5 秒，讓慢的機器也走得完
  for (let i = 0; i < 50; i++) { if (await check()) return true; await page.waitForTimeout(100); }
  return false;
};
const see = {
  首頁: async () => (await page.title()) === "預約系統" && page.url().endsWith("/"),
  選單: () => page.locator('nav a[href="/book.html"]').isVisible(),
  空白表單: async () => page.url().endsWith("/book.html") && (await title()) === "",
  等待: async () => (await text()) === "" && !(await page.isDisabled("#submit")),
  "E-4012 驗證失敗": async () => (await text()) === "E-4012 驗證失敗" && (await title()) === "",
  "E-4012 作業失敗": async () => (await text()) === "E-4012 作業失敗" && (await title()) === "",
  "E-4090 作業失敗": async () => (await text()) === "E-4090 作業失敗" && (await title()) === "",
  沒有任何訊息: async () => (await text()) === "" && (await title()) === "測試",
  訂到了: async () => (await text()) === "作業完成",
};
const path = (goal) => { // 從起點到某個狀態的最短路徑（一串事件）
  const from = new Map([[first, []]]);
  for (const s of from.keys()) for (const [ev, t] of Object.entries(states[s].on)) if (!from.has(t)) from.set(t, [...from.get(s), ev]);
  return from.get(goal);
};

let bad = 0, n = 0;
for (const [s, v] of Object.entries(states)) for (const [ev, to] of Object.entries(v.on)) {
  const srv = await start({ latency: 800 }); // 每條線一個新的伺服器，上一條還沒寫完的預約才不會混進來
  page = await browser.newPage();
  await page.goto(srv.url + "/");
  reply = v.kind === "wait" ? ev : undefined;
  const ended = v.kind === "wait" && page.waitForEvent(ev === "斷線" ? "requestfailed" : "response", (x) => (x.url().endsWith("/api/bookings")));
  for (const e of path(s)) await act[e]();
  await ended; // 有結果了才往下看，否則「沒有任何訊息」會和「還在等」分不出來
  if (v.kind !== "wait") await act[ev]();
  const ok = await until(see[to]);
  n++; if (!ok) bad++;
  console.log(`${ok ? "一致  " : "不一致"} ${s} ──${ev}──▶ ${to}`);
  await page.close();
  await srv.close();
}
console.log(`${n} 條線，不一致 ${bad} 條`);
await browser.close();
process.exitCode = bad ? 1 : 0;
