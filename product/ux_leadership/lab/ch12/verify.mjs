// 對任何一個 public 目錄檢查表單與復原的行為。用法：node ch12/verify.mjs --public ch12/public
// 同一組檢查可以跑原版（app/public）與改良版；原版的自製選單與多出來的 6 欄由 fill() 處理。
import path from "node:path";
import { createRequire } from "node:module";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const i = process.argv.indexOf("--public");
const dir = i > 0 ? process.argv[i + 1] : "ch12/public";
const srv = await start({ publicDir: path.resolve(dir), latency: 800 });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1000, height: 800 } });
const list = async (q = "") => (await page.request.get(`${srv.url}/api/bookings${q}`)).json();
const open = async (p) => { await page.request.post(srv.url + "/api/reset"); await page.goto(srv.url + p); };
const native = () => page.evaluate(() => document.querySelector("#room").tagName === "SELECT");
const GOOD = { room: "taipei", title: "測試", date: "2026/12/07", start: "10:00", end: "11:00" };
const EXTRA = { attendees: "3", dept: "D1", ext: "101", cost: "C1", purpose: "討論" };
async function fill(over = {}) {
  const v = { ...GOOD, ...EXTRA, ...over };
  if (await native()) await page.selectOption("#room", v.room);
  else if (v.room) { await page.click("#room"); await page.click(`#room li[data-v="${v.room}"]`); }
  for (const [k, x] of Object.entries(v)) if (k !== "room" && await page.locator(`[name=${k}]`).count()) await page.fill(`[name=${k}]`, x);
}
const left = () => page.evaluate(() => [...document.querySelectorAll("#f [name]")].map((e) => e.value).filter(Boolean).length);
const reply = () => page.waitForResponse((r) => r.url().endsWith("/api/bookings") && r.request().method() === "POST", { timeout: 3000 });
const calm = () => page.waitForTimeout(150);
const until = async (f, ms = 4000) => { for (let t = 0; t < ms; t += 50) { if (await f()) return true; await page.waitForTimeout(50); } return false; };

const checks = {
  "UX-17 欄位不超過後端要的 5 個": async () => { await open("/book.html"); const n = await page.locator("#f input, #f select, #f textarea, #f .select").count(); return [n <= 5, `${n} 欄`]; },
  "UX-06 每一欄都有真正的 label": async () => { await open("/book.html"); const [n, ok] = await page.locator("#f input, #f select, #f .select").evaluateAll((e) => [e.length, e.filter((x) => x.labels?.length).length]); return [n === ok, `${n} 欄中 ${ok} 欄有`]; },
  "UX-05 四種日期寫法都訂得到": async () => {
    const got = [];
    for (const d of ["2026/12/07", "2026-12-07", "12/7", "12月7日"]) { await open("/book.html"); await fill({ date: d }); const r = reply().catch(() => null); await page.click("#submit"); if ((await r)?.status() === 201) got.push(d); }
    return [got.length === 4, `成功：${got.join("、") || "無"}`];
  },
  "UX-04 漏填主旨，其他欄還在": async () => { await open("/book.html"); await fill({ title: "" }); const a = await left(); await page.click("#submit"); await calm(); const b = await left(); return [a === b, `送出前 ${a} 欄有資料，之後 ${b} 欄`]; },
  "UX-04 後端說時段被占，資料還在": async () => { await open("/book.html"); await fill({ date: "2026/12/03" }); const a = await left(); const r = reply(); await page.click("#submit"); await r; await calm(); const b = await left(); return [a === b, `送出前 ${a} 欄有資料，之後 ${b} 欄`]; },
  "UX-03 說得出哪一欄錯，焦點移過去": async () => {
    await open("/book.html"); await fill({ date: "下禮拜二" }); await page.click("#submit"); await calm();
    const [name, text] = await page.evaluate(() => { const e = document.activeElement; const ids = (e.getAttribute("aria-describedby") ?? "").split(" ").filter(Boolean); return [e.name ?? "", e.getAttribute("aria-invalid") === "true" ? ids.map((i) => document.getElementById(i)?.textContent).at(-1) ?? "" : ""]; });
    return [name === "date" && text.length > 0, name ? `焦點在 ${name}：${text}` : `訊息：${await page.textContent("#msg")}`];
  },
  "UX-02 連按兩次只訂到一筆": async () => {
    await open("/book.html"); await fill(); let n = 0; const count = (r) => { if (r.method() === "POST") n++; }; page.on("request", count);
    const r = reply(); await page.click("#submit"); await page.click("#submit", { force: true }); await r; await page.waitForTimeout(300); page.off("request", count);
    return [n === 1, `送出 ${n} 次請求，畫面：${(await page.textContent("#msg")).trim()}`];
  },
  "UX-07 取消後可以復原": async () => {
    await open("/mine.html"); await page.waitForSelector("#rows tr"); await page.locator("#rows tr").first().locator("button").last().click();
    await page.waitForTimeout(300); const undo = page.locator("#rows").getByText("復原"); const has = await undo.count(); if (has) await undo.click(); await calm();
    const n = (await list("?owner=alice")).length; return [has > 0 && n === 2, `復原入口 ${has} 個，後端剩 ${n} 筆`];
  },
  "UX-07 取消後離開頁面，真的取消": async () => {
    await open("/mine.html"); await page.waitForSelector("#rows tr"); await page.locator("#rows tr").first().locator("button").last().click();
    await page.goto(srv.url + "/"); const ok = await until(async () => (await list("?owner=alice")).length === 1); return [ok, `後端剩 ${(await list("?owner=alice")).length} 筆`];
  },
  "只用鍵盤訂得到（表單內）": async () => {
    await open("/book.html"); if (!(await native())) return [false, "會議室選單停不到，走不下去"];
    await page.locator("nav a").first().focus();
    for (let k = 0; k < 10 && (await page.evaluate(() => document.activeElement.id)) !== "room"; k++) await page.keyboard.press("Tab");
    await page.keyboard.type("Seoul"); // 原生選單：打字就會選到
    for (const t of ["鍵盤測試", "12/8", "下午2點", "15:00"]) { await page.keyboard.press("Tab"); await page.keyboard.type(t); }
    const r = reply().catch(() => null); await page.keyboard.press("Enter"); await r; await calm();
    const row = (await list("?date=2026-12-08"))[0]; return [row?.room === "seoul" && row?.start === "14:00", row ? `${row.room} ${row.date} ${row.start}–${row.end}` : "沒訂到"];
  },
  "axe：book.html 沒有違規": async () => {
    await open("/book.html"); await page.addScriptTag({ path: createRequire(import.meta.url).resolve("axe-core") });
    const v = await page.evaluate(async () => (await window.axe.run()).violations.map((x) => x.id)); return [v.length === 0, v.join("、") || "0 條"];
  },
};

let bad = 0;
console.log(dir);
for (const [name, fn] of Object.entries(checks)) {
  const [ok, note] = await fn();
  if (!ok) bad++;
  console.log(`  ${ok ? "過  " : "沒過"} ${name}｜${note}`);
}
console.log(`  ${Object.keys(checks).length} 項，沒過 ${bad} 項`);
await browser.close();
await srv.close();
process.exitCode = bad ? 1 : 0;
