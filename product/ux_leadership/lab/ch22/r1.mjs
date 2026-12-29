// 第一版真的走得完嗎？把切片套到現行 app 上，和原版各走一次同樣的三段路。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium } from "playwright";
import { ROOMS, start } from "../app/server.mjs";

const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ch22-"));
fs.cpSync("app/public", dir, { recursive: true });
fs.copyFileSync("ch22/public/book.js", path.join(dir, "book.js"));
const swap = (text, from, to) => { if (!from.test(text)) throw new Error(`找不到要取代的段落 ${from}`); return text.replace(from, to); };
for (const f of fs.readdirSync(dir).filter((f) => f.endsWith(".html"))) { // S01：兩個入口放到最前面，其餘先不動
  let t = swap(fs.readFileSync(path.join(dir, f), "utf8"), /<nav>/, '<nav><a href="/book.html">訂會議室</a><a href="/mine.html">我的預約</a>');
  if (f === "book.html") t = swap(t, /<div class="select" id="room"[\s\S]*?<\/ul><\/div>/, // S03：原生選單，附人數與設備
    `<select name="room" id="room" aria-label="會議室"><option value="">選擇會議室</option>${ROOMS.map((r) => `<option value="${r.id}" data-name="${r.name}">${r.name}，${r.capacity} 人，${r.equipment.join("、") || "無設備"}</option>`).join("")}</select>`);
  fs.writeFileSync(path.join(dir, f), t);
}

const browser = await chromium.launch();
const REST = { title: "客戶簡報", date: "2026/12/03", start: "10:00", end: "11:00", attendees: "4", dept: "D1", ext: "101", cost: "C1", purpose: "討論" };
async function walk(name, publicDir, isNew) {
  const srv = await start({ publicDir, latency: 100 });
  const page = await browser.newPage();
  const pick = async (v) => { if (isNew) return page.selectOption("#room", v); await page.click("#room"); await page.click(`#room li[data-v="${v}"]`); };
  const fill = async () => { await pick("taipei"); for (const [k, x] of Object.entries(REST)) await page.fill(`[name=${k}]`, x); };
  const kept = () => page.evaluate(() => [...document.querySelectorAll("#f input")].filter((i) => i.value).length);
  const send = async () => { await page.click("#submit"); await page.waitForFunction(() => document.querySelector("#msg").textContent); return page.textContent("#msg"); };
  console.log(`[${name}]`);
  await page.goto(srv.url);
  console.log("  首頁看得到寫著「訂會議室」的連結：", (await page.locator("nav a", { hasText: "訂會議室" }).count()) ? "有" : "沒有");
  await page.goto(srv.url + "/book.html");
  let api; page.on("response", async (r) => { if (r.request().method() === "POST") api = `${r.status()} ${await r.text()}`; });
  await fill();
  console.log("  撞到週會  畫面：", await send());
  console.log("            後端：", api);
  console.log(`            還留著 ${await kept()}/9 欄`);
  if (!(await kept())) await fill(); // 原版要整張重打
  await page.fill("[name=start]", "11:00"); await page.fill("[name=end]", "12:00");
  await page.evaluate(() => { document.querySelector("#msg").textContent = ""; });
  console.log("  改訂 11:00 畫面：", await send());
  await fill(); await page.fill("[name=date]", "2026/12/07");
  await page.route("**/api/bookings", (r) => r.abort());
  await page.evaluate(() => { document.querySelector("#msg").textContent = ""; });
  await page.click("#submit"); await page.waitForTimeout(500);
  console.log("  斷線      畫面：", (await page.textContent("#msg")) || "（沒有任何字）");
  await page.goto(srv.url + "/book.html"); // 只用鍵盤：Tab 停得到會議室嗎？
  let got = false;
  for (let i = 0; i < 12 && !got; i++) { await page.keyboard.press("Tab"); got = await page.evaluate(() => document.activeElement.id === "room"); }
  if (got) await page.keyboard.press("t");
  console.log("  只用鍵盤選會議室：", got ? `選到 ${await page.inputValue("#room")}` : "Tab 停不到");
  await page.close(); await srv.close();
}
await walk("現在的 app", "app/public", false);
await walk("套上第一版切片", dir, true);
await browser.close();
fs.rmSync(dir, { recursive: true });
