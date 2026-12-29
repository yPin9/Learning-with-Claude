// 驗證元件：axe（亮、暗、錯誤狀態）、鍵盤、報讀軟體拿得到的名稱，並和現行表單比較。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";
import { buildSite } from "./site.mjs";
import { button, field } from "./components.mjs";

const axeFile = createRequire(import.meta.url).resolve("axe-core/axe.min.js");
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ch28-"));
const browser = await chromium.launch();
const page = await browser.newPage();
const axe = async () => { await page.addScriptTag({ path: axeFile }); return page.evaluate(async () => (await axe.run()).violations.map((v) => v.id)); };

console.log("[axe] 四頁 × 兩種主題");
for (const theme of ["light", "dark"]) {
  const dir = path.join(tmp, theme); fs.mkdirSync(dir);
  await buildSite(dir, { theme });
  const srv = await start({ publicDir: dir });
  const bad = [];
  for (const f of ["book", "book-error", "mine", "rooms"]) { await page.goto(`${srv.url}/${f}.html`); bad.push(...(await axe())); }
  console.log(`  ${theme}：違規 ${bad.length} 條 ${bad.join("、")}`.trimEnd());
  await srv.close();
}

console.log("[選會議室] 只用鍵盤");
const neu = await start({ publicDir: path.join(tmp, "light") }), old = await start({ latency: 0 });
for (const [name, srv] of [["現行 <div>", old], ["元件 <select>", neu]]) {
  await page.goto(srv.url + "/book.html");
  let hit = 0;
  for (let i = 1; i <= 20 && !hit; i++) { await page.keyboard.press("Tab"); if (await page.evaluate(() => document.activeElement.id === "room")) hit = i; }
  if (hit) await page.keyboard.type("Tok");
  const v = await page.evaluate(() => { const r = document.querySelector("#room"); return r.value ?? r.dataset.value; });
  console.log(`  ${name}：${hit ? `第 ${hit} 次 Tab 停到，打 Tok 選到「${v}」` : `按 20 次 Tab 都停不到，值是「${v}」`}`);
}

console.log("[無障礙樹] 日期欄出錯時");
await page.goto(neu.url + "/book-error.html");
const snap = await page.locator("#date").evaluate((e) => ({ name: e.labels[0].textContent, about: e.getAttribute("aria-describedby").split(" ").map((i) => document.getElementById(i).textContent).join(" / "), invalid: e.getAttribute("aria-invalid") }));
console.log(`  元件：名稱「${snap.name}」、說明「${snap.about}」、invalid=${snap.invalid}`);
await page.goto(old.url + "/book.html");
await page.fill("[name=date]", "下週一"); await page.click("#submit");
console.log(`  現行：${await page.locator("[name=date]").evaluate((e) => `label ${e.labels.length} 個、describedby ${e.getAttribute("aria-describedby")}、invalid ${e.ariaInvalid}、欄位值「${e.value}」`)}；訊息「${await page.textContent("#msg")}」`);

console.log("[用錯的時候]");
for (const [what, fn] of [["按鈕沒給字", () => button({ label: "" })], ["按鈕只放 ✕", () => button({ label: "✕" })], ["欄位沒給 label", () => field({ id: "ext" })], ["自創一種按鈕", () => button({ label: "送出", kind: "super" })]])
  try { fn(); console.log(`  ${what}：沒有擋`); } catch (e) { console.log(`  ${what} → ${e.message}`); }

await neu.close(); await old.close(); await browser.close();
fs.rmSync(tmp, { recursive: true });
