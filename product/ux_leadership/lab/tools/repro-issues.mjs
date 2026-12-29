// 逐條重現 app/public 裡刻意埋的 UX 問題（UX-01～UX-18）。用法：node tools/repro-issues.mjs [UX-05 ...]
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const only = process.argv.slice(2);
const srv = await start({ latency: 800 });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1000, height: 700 } });
const go = async (p) => { await page.request.post(srv.url + "/api/reset"); await page.goto(srv.url + p); };
const fill = async (over = {}) => {
  await page.click("#room"); await page.click('#room li[data-v="taipei"]');
  const v = { title: "測試", date: "2026/12/07", start: "10:00", end: "11:00", attendees: "3", dept: "D1", ext: "101", cost: "C1", purpose: "討論", ...over };
  for (const [k, x] of Object.entries(v)) await page.fill(`[name=${k}]`, x);
};
const lum = (rgb) => { const [r, g, b] = rgb.match(/\d+/g).slice(0, 3).map((c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };

const checks = {
  "UX-01": async () => { await go("/"); const t = (await page.locator("nav a, nav .menu").evaluateAll((e) => e.map((x) => x.firstChild.textContent))).join("、"); return [!/會議室|預約/.test(t), `導覽文字：${t}`]; },
  "UX-02": async () => { await go("/book.html"); await fill(); await page.click("#submit"); await page.waitForTimeout(300); const m = await page.textContent("#msg"); const d = await page.isDisabled("#submit"); return [m === "" && !d, `送出後 300 ms：訊息「${m}」、按鈕停用＝${d}`]; },
  "UX-03": async () => { await go("/book.html"); await page.click("#submit"); const m = await page.textContent("#msg"); return [m === "E-4012 驗證失敗", `空白送出：「${m}」`]; },
  "UX-04": async () => { await go("/book.html"); await fill({ ext: "" }); await page.click("#submit"); const v = await page.inputValue("[name=title]"); return [v === "", `漏填分機後，主旨欄剩「${v}」`]; },
  "UX-05": async () => { await go("/book.html"); await fill({ date: "2026-12-07" }); await page.click("#submit"); const m = await page.textContent("#msg"); return [m.startsWith("E-4012"), `日期填 2026-12-07：「${m}」`]; },
  "UX-06": async () => { await go("/book.html"); const n = await page.locator("form input").evaluateAll((e) => [e.length, e.filter((x) => x.labels.length === 0).length]); return [n[0] === n[1], `${n[0]} 個輸入欄，${n[1]} 個沒有 label`]; },
  "UX-07": async () => { await go("/mine.html"); await page.waitForSelector("#rows tr"); const a = await page.locator("#rows tr").count(); await page.locator("#rows tr").first().locator("button").nth(1).click(); await page.waitForFunction((n) => document.querySelectorAll("#rows tr").length < n, a); const b = await page.locator("#rows tr").count(); const undo = await page.getByText("復原").count(); return [b === a - 1 && undo === 0, `按一下 ✕：${a} 筆 → ${b} 筆，復原入口 ${undo} 個`]; },
  "UX-08": async () => { await go("/book.html"); const s = await page.locator(".btn").evaluateAll((e) => e.map((x) => [x.textContent, getComputedStyle(x).backgroundColor])); return [s[0][1] === s[1][1] && s[0][0] === "清除", `按鈕：${s.map((x) => x.join(" ")).join("｜")}`]; },
  "UX-09": async () => { await go("/book.html"); await page.click("#room"); const t = await page.locator("#room li").allTextContents(); return [t.every((x) => !/\d|人/.test(x)), `選單內容：${t.join("、")}（沒有容量與設備）`]; },
  "UX-10": async () => { await go("/book.html"); await fill({ date: "2026/12/03" }); await page.click("#submit"); await page.waitForFunction(() => document.querySelector("#msg").textContent); const m = await page.textContent("#msg"); return [m === "E-4090 作業失敗", `撞到 12/03 週會：「${m}」`]; },
  "UX-11": async () => { await go("/mine.html"); await page.waitForSelector("td.status"); const [c, b] = await page.locator("td.status").first().evaluate((e) => [getComputedStyle(e).color, getComputedStyle(document.body).backgroundColor]); const r = (lum(b) + 0.05) / (lum(c) + 0.05); return [r < 4.5, `狀態文字 ${c} 對 ${b}：${r.toFixed(2)}:1（WCAG AA 要 4.5:1）`]; },
  "UX-12": async () => { await go("/book.html"); const seen = []; for (let i = 0; i < 20; i++) { await page.keyboard.press("Tab"); seen.push(await page.evaluate(() => document.activeElement.id || document.activeElement.name || document.activeElement.tagName)); } return [!seen.includes("room"), `按 20 次 Tab 經過：${[...new Set(seen)].join(" ")}`]; },
  "UX-13": async () => { await go("/rooms.html"); await page.evaluate(() => { window.cls = 0; new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.cls += e.value; }).observe({ type: "layout-shift", buffered: true }); }); await page.waitForTimeout(2500); const c = await page.evaluate(() => window.cls); return [c > 0.1, `版面位移總和 ${c.toFixed(3)}（CLS 良好門檻 0.1）`]; },
  "UX-14": async () => { await go("/rooms.html"); await page.waitForSelector(".card"); await page.evaluate(() => { window.d = []; new PerformanceObserver((l) => window.d.push(...l.getEntries().map((e) => e.duration))).observe({ type: "event", durationThreshold: 16 }); }); await page.locator("#q").pressSequentially("t"); await page.waitForTimeout(800); const m = await page.evaluate(() => Math.max(0, ...window.d)); return [m > 200, `按一個鍵，最長互動 ${m} ms（INP 良好門檻 200 ms）`]; },
  "UX-15": async () => { await go("/upgrade.html"); const c = await page.isChecked("#addon"); const t = await page.textContent("#no"); return [c && t.includes("浪費"), `加購預先勾選＝${c}；拒絕選項：「${t}」`]; },
  "UX-16": async () => { const w = new Set(); for (const p of ["/book.html", "/mine.html"]) { await go(p); await page.waitForTimeout(300); const t = await page.evaluate(() => document.body.textContent + document.title); for (const k of ["預約", "登記", "申請", "單據"]) if (t.includes(k)) w.add(k); } return [w.size >= 3, `同一件事的叫法：${[...w].join("、")}`]; },
  "UX-17": async () => { await go("/book.html"); const n = await page.locator("form input").count(); const api = ["room", "title", "date", "start", "end"]; return [n + 1 > api.length * 2, `表單 ${n + 1} 欄，後端只用 ${api.length} 欄`]; },
  "UX-18": async () => { await go("/mine.html"); for (const id of [1, 3]) await page.request.delete(`${srv.url}/api/bookings/${id}?user=alice`); await page.goto(srv.url + "/mine.html"); await page.waitForTimeout(400); const t = (await page.textContent("#rows")).trim(); return [t === "", `沒有預約時，表格內容：「${t}」`]; },
};

let bad = 0;
for (const [id, fn] of Object.entries(checks)) {
  if (only.length && !only.includes(id)) continue;
  const [ok, note] = await fn();
  if (!ok) bad++;
  console.log(`${id} ${ok ? "重現" : "沒重現"}  ${note}`);
}
await browser.close();
await srv.close();
process.exitCode = bad ? 1 : 0;
