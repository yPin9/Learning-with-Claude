// 量一個 public 目錄的會議室頁：LCP、CLS、INP。用法：node ch30/measure.mjs [--budget] ch13/public ch30/public
// 量測用 Google 的 web-vitals 套件；按鍵不等前一鍵處理完就送出，和真人打字一樣。
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const VITALS = path.join(path.dirname(fileURLToPath(import.meta.url)), "../node_modules/web-vitals/dist/web-vitals.attribution.iife.js");
const DESKTOP = { width: 1000, height: 700 }, PHONE = { width: 412, height: 823 };
export const VISITS = [
  { name: "桌機，看一眼", viewport: DESKTOP, keys: "" },
  { name: "手機寬度，看一眼", viewport: PHONE, keys: "" },
  { name: "桌機，打一個字 o", viewport: DESKTOP, keys: "o" },
  { name: "桌機，一口氣打 tokyo", viewport: DESKTOP, keys: "tokyo", gap: 120 },
];
export const BUDGET = { lcp: 2500, cls: 0.1, inp: 200 }; // web.dev 的「良好」門檻

export async function typeFast(page, keys, gap = 120) {
  const cdp = await page.context().newCDPSession(page), sent = [];
  for (const [i, ch] of [...keys].entries()) {
    if (i) await new Promise((r) => setTimeout(r, gap));
    sent.push(cdp.send("Input.dispatchKeyEvent", { type: "keyDown", text: ch, key: ch }), cdp.send("Input.dispatchKeyEvent", { type: "keyUp", key: ch }));
  }
  await Promise.all(sent);
}

export async function measure(browser, publicDir, { viewport = DESKTOP, keys = "", gap, after, settle = 2000 } = {}) {
  const srv = await start({ publicDir: path.resolve(publicDir) });
  const page = await browser.newPage({ viewport });
  await page.addInitScript(fs.readFileSync(VITALS, "utf8") + "\n;window.webVitals = webVitals;");
  await page.addInitScript(() => {
    const got = (window.got = { lcp: null, cls: 0, inp: null, shifts: [] }), all = { reportAllChanges: true };
    webVitals.onLCP((m) => { got.lcp = m.value; got.lcpEl = m.attribution.target; }, all);
    webVitals.onCLS((m) => { got.cls = m.value; }, all);
    webVitals.onINP((m) => { got.inp = m.value; got.parts = [m.attribution.inputDelay, m.attribution.processingDuration, m.attribution.presentationDelay]; }, { ...all, durationThreshold: 16 });
    new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) got.shifts.push({ at: e.startTime, value: e.value }); }).observe({ type: "layout-shift", buffered: true });
  });
  await page.goto(srv.url + "/rooms.html");
  await page.waitForTimeout(settle); // 圖片約 0.6 秒、公告 1.2 秒後才到
  if (keys) {
    await page.focus("#q");
    await typeFast(page, keys, gap);
    await page.waitForTimeout(1300);
  }
  const r = await page.evaluate(() => ({ ...window.got, overflow: document.documentElement.scrollWidth - innerWidth }));
  if (after) r.extra = await after(page);
  await page.close();
  await srv.close();
  if (r.lcp === null || (keys && r.inp === null)) throw new Error("沒有量到數字，不能當成通過"); // 量測壞掉時，0 看起來也像滿分
  return r;
}
export const over = (r, b = BUDGET) => Object.keys(b).filter((k) => r[k] !== null && r[k] > b[k]);

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const args = process.argv.slice(2), strict = args.includes("--budget"), dirs = args.filter((a) => !a.startsWith("--"));
  if (!dirs.length) { console.error("沒有給目錄，什麼都沒量，不能當成通過"); process.exit(2); }
  const browser = await chromium.launch();
  for (const dir of dirs) {
    console.log(`${dir}\n  造訪方式｜LCP（最大的元素）｜CLS｜INP｜超出預算`);
    const rows = [];
    let bad = 0;
    for (let i = 0; i < VISITS.length; i += 2) rows.push(...await Promise.all(VISITS.slice(i, i + 2).map((v) => measure(browser, dir, v)))); // 兩個一組，太多分頁會互搶 CPU
    rows.forEach((r, i) => {
      const o = over(r);
      bad += o.length;
      const inp = r.inp === null ? "沒有互動" : `${Math.round(r.inp)} ms`;
      console.log(`  ${VISITS[i].name}｜${(r.lcp / 1000).toFixed(1)} 秒（${r.lcpEl.split(">").at(-1)}）｜${r.cls.toFixed(3)}｜${inp}｜${o.map((k) => k.toUpperCase()).join("、") || "無"}`);
    });
    const [wait, work, paint] = rows[2].parts.map(Math.round);
    console.log(`  打一個字的時間組成：輸入延遲 ${wait} ms、處理 ${work} ms、呈現 ${paint} ms`);
    console.log(`  位移發生在：${rows[0].shifts.map((s) => `${(s.at / 1000).toFixed(1)} 秒 +${s.value.toFixed(3)}`).join("、") || "沒有位移"}`);
    console.log(`  結論：${bad ? `超出預算 ${bad} 項，擋下` : "全部在預算內"}`);
    if (strict && bad) process.exitCode = 1;
  }
  await browser.close();
}
