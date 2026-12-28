// 四個版本 × 八個狀態：axe、假控制項、label、窄畫面、輸入框外框。用法：node ch32/scan.mjs
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";
import { STATES, TAGS, visit, axe, suspects } from "./lib.mjs";

const browser = await chromium.launch();
const lum = (rgb) => { const [r, g, b] = rgb.map((c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };

async function one([label, dir]) {
  const srv = await start({ publicDir: path.resolve(dir), latency: 0 }), page = await browser.newPage();
  const rules = {}; let wide = [], fake = 0, nolabel = 0, border = 99;
  for (const name of Object.keys(STATES)) {
    await visit(page, srv.url, name);
    for (const v of await axe(page)) rules[v.id] = (rules[v.id] ?? 0) + v.n;
    if (!name.includes("：")) { // 同一頁的不同狀態不重複計
      const s = await suspects(page); fake += s.fake; nolabel += s.nolabel;
      const c = await page.evaluate(() => { const e = document.querySelector("main input:not([type=checkbox])"); return e && [getComputedStyle(e).borderTopColor.match(/\d+/g).slice(0, 3).map(Number), [255, 255, 255]]; });
      if (c) border = Math.min(border, ratio(...c));
      await page.setViewportSize({ width: 320, height: 640 }); // 1280 px 寬的螢幕放大 400%
      const w = await page.evaluate(() => document.documentElement.scrollWidth); if (w > 320) wide.push(`${name} ${w}px`);
      await page.setViewportSize({ width: 1280, height: 720 });
    }
  }
  await page.close(); await srv.close();
  return [label, [
    ["axe（A、AA 規則）", Object.entries(rules).map(([k, n]) => `${k} ${n} 處`).join("、") || "0 處"],
    ["像控制項、鍵盤停不到", `${fake} 個`], ["沒有 <label> 的欄位", `${nolabel} 個`],
    ["320 px 寬要左右捲", wide.join("、") || "沒有"], ["輸入框外框對比（要 3:1）", `${(Math.floor(border * 100) / 100).toFixed(2)}:1`]]];
}
// Ch 14 的視覺＋本章的會議室頁，合起來才是完整的修正版
const both = fs.mkdtempSync(path.join(os.tmpdir(), "ch32-"));
fs.cpSync("ch14/public", both, { recursive: true });
for (const f of ["rooms.html", "rooms.js"]) fs.copyFileSync(`ch32/public/${f}`, path.join(both, f));
fs.appendFileSync(path.join(both, "style.css"), "\n.card img { max-width: 100%; height: auto; }\n");

for (const [dir, rows] of await Promise.all([["app/public", "app/public"], ["ch13/public", "ch13/public"], ["ch32/public", "ch32/public"], ["ch32＋ch14 的樣式", both]].map(one))) {
  console.log(dir);
  for (const r of rows) console.log(`  ${r.join("：")}`);
}

const page = await browser.newPage();
await page.addScriptTag({ path: "node_modules/axe-core/axe.min.js" });
const [n, sc] = await page.evaluate((tags) => { // 標籤像 wcag143 → 1.4.3
  const rules = window.axe.getRules(tags), s = new Set(rules.flatMap((r) => r.tags).map((t) => t.match(/^wcag(\d)(\d)(\d+)$/)?.slice(1).join(".")).filter(Boolean));
  return [rules.length, [...s]];
}, TAGS);
const { rows } = await import("./acr.mjs");
const mine = rows.filter((r) => sc.includes(r.sc));
console.log(`[涵蓋範圍] axe 帶 A、AA 標籤的規則 ${n} 條，碰得到 ${rows.length} 條準則中的 ${mine.length} 條`);
console.log(`  完全沒有規則的例子：${rows.filter((r) => !sc.includes(r.sc) && ["2.1.2", "2.4.3", "2.4.7", "1.4.10", "2.4.11", "3.3.1", "4.1.3"].includes(r.sc)).map((r) => `${r.sc} ${r.name}`).join("、")}`);
await browser.close(); fs.rmSync(both, { recursive: true });
