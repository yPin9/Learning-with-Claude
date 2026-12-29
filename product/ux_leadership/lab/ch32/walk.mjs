// 只用鍵盤，從首頁訂一間會議室，再取消、復原。不呼叫 click() 與 focus()，走不下去就停。
// 用法：node ch32/walk.mjs app/public ch32/public
import path from "node:path";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const LIMIT = 40; // 一頁最多按幾次 Tab；最長的頁面也只有十幾個停靠點
export async function walk(page, url) {
  const log = [], bad = new Set();
  const here = () => page.evaluate(() => {
    const e = document.activeElement, r = e.getBoundingClientRect(), s = getComputedStyle(e);
    const top = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
    return { body: e === document.body, name: e.getAttribute("aria-label") || e.labels?.[0]?.textContent || e.textContent.trim(), id: e.id, href: e.getAttribute("href"),
      ring: s.outlineStyle !== "none" && parseFloat(s.outlineWidth) > 0, covered: !e.contains(top) };
  });
  // 按 Tab 直到停在要找的東西上；沿路檢查焦點框看不看得到、有沒有被蓋住
  async function tabTo(what, hit, key = "Tab") {
    const seen = [];
    for (let i = 1; i <= LIMIT; i++) {
      await page.keyboard.press(key);
      const h = await here();
      if (h.body) continue; // 繞出頁面再回來
      if (!h.ring) bad.add(`看不到焦點框：${h.name}`);
      if (h.covered) bad.add(`焦點被蓋住：${h.name}`);
      if (hit(h)) return i;
      seen.push(h.name || h.id || "（沒有名稱）");
    }
    throw new Error(`按 ${LIMIT} 次 Tab 找不到「${what}」，只停過：${[...new Set(seen)].join("、") || "沒有"}`);
  }
  const step = (t) => log.push(t);
  const says = (re) => page.waitForFunction((s) => new RegExp(s).test(document.querySelector("#msg").textContent), re.source, { timeout: 2500 }).catch(() => { throw new Error(`沒有看到「${re.source}」的訊息`); });
  const type = async (id, text) => { const n = await tabTo(id, (h) => h.id === id); await page.keyboard.type(text); return n; };
  try {
    await page.goto(url + "/");
    let n = await tabTo("訂會議室的連結", (h) => h.href === "/book.html");
    await page.keyboard.press("Enter"); await page.waitForURL(/book/);
    step(`首頁 → 訂房頁：${n} 次 Tab`);
    n = await type("room", "Seoul"); step(`選到 Seoul：${n} 次 Tab`);
    await type("title", "鍵盤測試"); await type("date", "下禮拜二"); await type("start", "下午2點"); await type("end", "15:00");
    await page.keyboard.press("Enter"); await says(/還沒訂到/);
    const h = await here();
    if (h.id !== "date") throw new Error(`日期寫錯，焦點卻在「${h.name || "頁面開頭"}」`);
    step("日期寫錯：焦點自己回到日期欄");
    await page.keyboard.press("ControlOrMeta+a"); await page.keyboard.type("12/8");
    n = await tabTo("送出按鈕", (x) => x.id === "submit"); await page.keyboard.press("Enter"); await says(/訂好了/);
    step(`改完再按 ${n} 次 Tab 到「訂會議室」按鈕：訂好了`);
    n = await tabTo("我的預約的連結", (x) => x.href === "/mine.html", "Shift+Tab");
    await page.keyboard.press("Enter"); await page.waitForURL(/mine/); await page.waitForSelector("#rows tr");
    n = await tabTo("取消這筆的按鈕", (x) => /取消預約：鍵盤測試/.test(x.name));
    await page.keyboard.press("Enter"); await says(/已取消/);
    await page.keyboard.press("Enter"); await says(/已復原/);
    step(`我的預約：${n} 次 Tab 找到那一筆，取消後在原地復原`);
  } catch (e) { return { ok: false, log, why: e.message.split("\n")[0], bad: [...bad] }; }
  return { ok: bad.size === 0, log, why: "", bad: [...bad] };
}

if (import.meta.main) {
  const browser = await chromium.launch();
  for (const dir of process.argv.slice(2)) {
    const srv = await start({ publicDir: path.resolve(dir), latency: 0 }), page = await browser.newPage();
    const r = await walk(page, srv.url);
    console.log(dir);
    for (const l of r.log) console.log(`  過   ${l}`);
    if (r.why) console.log(`  卡住 ${r.why}`);
    for (const b of r.bad) console.log(`  問題 ${b}`);
    console.log(r.ok ? "  走完了" : "  沒走完");
    // 首頁走不過去時，直接輸入網址再試一次選會議室
    if (!r.ok && !r.log.length) {
      await page.goto(srv.url + "/book.html");
      const seen = [];
      for (let i = 0; i < 20; i++) { await page.keyboard.press("Tab"); seen.push(await page.evaluate(() => document.activeElement.id === "room")); }
      console.log(`  直接打開訂房頁：按 20 次 Tab，${seen.includes(true) ? "停得到" : "停不到"}會議室選單`);
    }
    await page.close(); await srv.close();
  }
  await browser.close();
}
