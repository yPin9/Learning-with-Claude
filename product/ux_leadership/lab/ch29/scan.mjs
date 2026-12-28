// 量採用率：原始碼裡有多少寫死的顏色與裸控制項，以及實際跑起來的畫面上有多少控制項來自設計系統（class 以 ds- 開頭）。
// 用法：node ch29/scan.mjs    掃現行 app、ch28 的四頁、以及一份「趕上線」的改動
// 也可以匯入：scanSource(目錄)、scanPages(browser, 目錄, 頁名陣列)
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";
import { buildSite } from "../ch28/site.mjs";

const COLOR = /#[0-9a-f]{3,8}\b|\b(?:rgb|hsl)a?\([^)]*\)/gi;
const RAW = /<(button|input|select|textarea)\b[^>]*>/gi;
export function scanSource(dir) {
  const files = fs.readdirSync(dir, { recursive: true }).filter((f) => /\.(html|css|m?js)$/.test(f) && f !== "tokens.css");
  let colors = [], raw = 0, inline = 0;
  for (const f of files) {
    const t = fs.readFileSync(path.join(dir, f), "utf8");
    colors.push(...(t.match(COLOR) ?? []).map((c) => c.toLowerCase()));
    inline += (t.match(/ style="/g) ?? []).length;
    // 欄位的 input 本身沒有 ds- class，要看它是不是被 ds-field 包住
    const inField = (t.match(/<div class="ds-field">.*?<\/div>/gs) ?? []).join("");
    raw += (t.match(RAW) ?? []).filter((x) => !x.includes("ds-")).length - (inField.match(RAW) ?? []).length;
  }
  return { colors: colors.length, distinct: new Set(colors).size, raw, inline };
}
export async function scanPages(browser, dir, pages) {
  const srv = await start({ publicDir: dir, latency: 0 }), page = await browser.newPage();
  const n = { ds: 0, raw: 0, fake: 0 };
  for (const p of pages) {
    await page.goto(`${srv.url}/${p}.html`, { waitUntil: "networkidle" });
    const r = await page.evaluate(() => {
      const c = [...document.querySelectorAll("button, input, select, textarea")], ds = c.filter((e) => e.closest(".ds-field, .ds-button")).length;
      // 假控制項：游標是手指、自己不是也不在可聚焦元素裡，取最外層
      const hand = [...document.querySelectorAll("body *")].filter((e) => getComputedStyle(e).cursor === "pointer" && !e.closest("a, button, input, select, textarea, label, [tabindex]"));
      return { ds, raw: c.length - ds, fake: hand.filter((e) => !hand.includes(e.parentElement)).length };
    });
    for (const k in n) n[k] += r[k];
  }
  await page.close(); await srv.close();
  return n;
}
const show = (name, s, p) => console.log(`${name}｜${s.colors} 處（${s.distinct} 種）｜${s.inline}｜${s.raw}｜${p.ds}｜${p.raw}｜${p.fake}｜${((100 * p.ds) / (p.ds + p.raw + p.fake)).toFixed(0)}%`);

if (import.meta.main) {
  const browser = await chromium.launch();
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ch29-"));
  const app = path.join(import.meta.dirname, "../app/public"), neu = path.join(tmp, "new"), rush = path.join(tmp, "rush");
  fs.mkdirSync(neu); await buildSite(neu); fs.cpSync(neu, rush, { recursive: true });
  const f = path.join(rush, "rooms.html"); // 年底活動：某個小隊直接在頁面上加一個促銷按鈕
  fs.writeFileSync(f, fs.readFileSync(f, "utf8").replace("</main>", '<button style="background:#2ecc71;color:#fff;border:0;padding:6px 10px">立即搶訂</button></main>'));

  console.log("範圍｜寫死的顏色｜行內樣式｜原始碼裸控制項｜畫面：來自系統｜畫面：裸｜畫面：假｜採用率");
  const NEW = ["book", "book-error", "mine", "rooms"];
  const base = scanSource(neu), after = scanSource(rush);
  show("現行 app", scanSource(app), await scanPages(browser, app, ["index", "book", "mine", "rooms", "upgrade"]));
  show("ch28 四頁", base, await scanPages(browser, neu, NEW));
  show("ch28＋趕上線", after, await scanPages(browser, rush, NEW));

  console.log("[棘輪] 只准變少，不准變多");
  for (const k of ["colors", "inline", "raw"]) console.log(`  ${k.padEnd(6)} 基準 ${base[k]} → 這次 ${after[k]} ${after[k] > base[k] ? "擋下" : "通過"}`);
  await browser.close(); fs.rmSync(tmp, { recursive: true });
}
