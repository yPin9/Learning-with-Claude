// 真的開頁面收一次 RUM：全部都收的版本會帶走什麼，允許清單的版本剩下什麼，以及欄位層級的錯誤告訴我們什麼。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium } from "playwright";
import { flagService, startFront } from "./server.mjs";

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ch33-")), dir = path.join(tmp, "v2");
fs.cpSync("ch13/public", dir, { recursive: true });
fs.copyFileSync("ch33/rum.js", path.join(dir, "rum.js"));
fs.copyFileSync("node_modules/web-vitals/dist/web-vitals.js", path.join(dir, "web-vitals.js"));
const patch = (f, pairs) => { const p = path.join(dir, f); let t = fs.readFileSync(p, "utf8"); for (const [a, b] of pairs) { if (!t.includes(a)) throw new Error(`找不到 ${a}`); t = t.replace(a, b); } fs.writeFileSync(p, t); };
patch("book.html", [["</body>", '<script type="module" src="/rum.js"></script>\n</body>']]);
patch("book.js", [ // 四個埋點
  ["  showError(name, r.error ?", '  if (r.error) window.ux?.("field_error", { field: name, rule: r.error });\n  showError(name, r.error ?'],
  ["  setSending(true);", '  window.ux?.("submit");\n  setSending(true);'],
  ["  if (res.ok) {", '  window.ux?.(res.ok ? "submit_ok" : "submit_fail", body);\n  if (res.ok) {'],
]);
const flags = JSON.parse(fs.readFileSync("ch33/flags.json", "utf8")), svc = await flagService(flags);
const front = await startFront({ source: svc.url, dirs: { v1: "app/public", v2: dir } });
const browser = await chromium.launch(), page = await browser.newPage();

// 「全部都收」的寫法：每次輸入都把值、網址記下來。許多錄製工具在沒有遮罩時就是這樣。
await page.addInitScript(() => { window.naive = []; addEventListener("change", (e) => window.naive.push({ url: location.href, field: e.target.name, value: e.target.value }), true); });
await page.goto(front.url + "/book.html?from=mail&to=linda@example.com");
await page.waitForLoadState("networkidle");
await page.selectOption("#room", "seoul");
for (const [k, v] of [["title", "阿哲績效改善面談"], ["date", "下禮拜二"], ["start", "10:00"], ["end", "11:00"]]) { await page.fill(`[name=${k}]`, v); await page.press(`[name=${k}]`, "Tab"); }
await page.click("#submit");
await page.fill("[name=date]", "12/8"); await page.click("#submit");
await page.waitForFunction(() => document.querySelector("#msg").textContent.startsWith("訂好了"));
const naive = await page.evaluate(() => window.naive);
await page.goto("about:blank"); // 離開頁面，觸發送出
for (let i = 0; i < 40 && !front.rum.length; i++) await new Promise((r) => setTimeout(r, 50));

console.log("[全部都收] 其中兩筆");
for (const e of naive.filter((x) => ["title", "date"].includes(x.field)).slice(0, 2)) console.log(`  ${JSON.stringify({ ...e, url: e.url.replace(front.url, "https://app") })}`);
console.log("[允許清單] 送出的全部");
const vitals = front.rum.filter((e) => e.type === "vital");
for (const e of front.rum.filter((e) => e.type !== "vital")) console.log(`  ${JSON.stringify(e)}`);
console.log(`  另有 ${vitals.length} 筆效能指標：${vitals.map((e) => e.name).sort().join("、")}`);
const text = JSON.stringify(front.rum), leak = ["阿哲", "linda", "下禮拜二", "12/8"].filter((w) => text.includes(w));
console.log(`[檢查] 主旨、信箱、輸入值出現在紀錄裡：${leak.length} 個`);
if (leak.length || !vitals.length) process.exitCode = 1;
await browser.close(); await front.close(); await svc.close(); fs.rmSync(tmp, { recursive: true });
