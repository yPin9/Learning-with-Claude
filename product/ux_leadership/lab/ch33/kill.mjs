// 關閉開關演練：按下去多久生效、填到一半的人怎麼辦、flag 服務掛掉時看到什麼。
import fs from "node:fs";
import path from "node:path";
import { chromium } from "playwright";
import { flagService, startFront } from "./server.mjs";

const flags = JSON.parse(fs.readFileSync(path.join(import.meta.dirname, "flags.json"), "utf8"));
const svc = await flagService(flags), dirs = { v1: "app/public", v2: "ch13/public" };
const front = await startFront({ source: svc.url, dirs });
const browser = await chromium.launch();
const as = async (tenant, url = front.url) => { const c = await browser.newContext(); await c.addCookies([{ name: "tenant", value: tenant, url }, { name: "user", value: `${tenant}-1`, url }]); return c.newPage(); };
const version = (page) => page.evaluate(() => document.documentElement.dataset.form);
const open = async (page, url = front.url) => { await page.goto(url + "/book.html"); return version(page); };
const FORM = (v) => ({ v1: "舊版 11 欄", v2: "新版 5 欄" })[v];

console.log("[放量 10%] 同一家公司每次都看到同一版");
for (const t of ["beichen", "T007", "T023"]) { const p = await as(t), seen = []; for (let i = 0; i < 3; i++) seen.push(await open(p)); console.log(`  ${t}：${[...new Set(seen)].map(FORM).join("、")}（${front.exposures.at(-1).reason}）`); await p.context().close(); }

console.log("[按下關閉]");
const filling = await as("beichen"), fresh = await as("beichen");
await open(filling);
await filling.selectOption("#room", "seoul"); await filling.fill("[name=title]", "填到一半"); await filling.fill("[name=date]", "12/9");
svc.state.flags["booking-form-v2"].killed = true;
const t0 = performance.now(); let v; do { v = await open(fresh); } while (v !== "v1" && performance.now() - t0 < 5000);
console.log(`  重新打開頁面的人：${FORM(v)}，${performance.now() - t0 < 1000 ? "1 秒內" : "超過 1 秒"}生效，沒有重新部署`);
await filling.fill("[name=start]", "10:00"); await filling.fill("[name=end]", "11:00"); await filling.click("#submit");
await filling.waitForFunction(() => /訂好了|失敗/.test(document.querySelector("#msg").textContent));
console.log(`  填到一半的人：畫面還是${FORM(await version(filling))}，送出後「${await filling.textContent("#msg")}」`);

console.log("[flag 服務掛掉]");
svc.state.flags["booking-form-v2"].killed = false; await new Promise((r) => setTimeout(r, 500));
await svc.close(); await new Promise((r) => setTimeout(r, 500));
console.log(`  原本就在跑的伺服器：${FORM(await open(fresh))}（沿用上一次拿到的設定）`);
const cold = await startFront({ source: svc.url, dirs }), p = await as("beichen", cold.url);
console.log(`  這時候重新啟動的伺服器：${FORM(await open(p, cold.url))}（${cold.exposures.at(-1).reason}）`);
await browser.close(); await front.close(); await cold.close();
