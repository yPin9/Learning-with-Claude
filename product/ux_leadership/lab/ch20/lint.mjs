// 黑暗模式 lint。用法：node ch20/lint.mjs [--render] <目錄或 html 檔> ...
// 靜態層只讀 HTML 原始碼；--render 再用瀏覽器打開，看畫面上實際的狀態。
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const MONEY = /\d+\s*元|NT\$|加購|訂閱|續約|每月/;
const SHAME = [/我(願意|寧願|想)?繼續/, /不在乎|不需要(省|安全|保護)|放棄(優惠|保障)/, /浪費/];
const strip = (s) => s.replace(/<[^>]*>/g, "").replace(/\s+/g, " ").trim();

export function lintHtml(html) {
  const out = [];
  // 規則 1：預先勾選的 checkbox／radio。旁邊的字提到錢是 error，否則是 warn
  for (const m of html.matchAll(/<input\b[^>]*type=["']?(?:checkbox|radio)[^>]*>/gi)) {
    if (!/\schecked(?=[\s>=/])/i.test(m[0])) continue;
    const label = strip(html.slice(m.index, m.index + 300).split(/<\/label>/i)[0]);
    out.push({ rule: "preselected", level: MONEY.test(label) ? "error" : "warn", text: label });
  }
  // 規則 2：拒絕選項的文字在羞辱人
  for (const m of html.matchAll(/<(a|button)\b[^>]*>([\s\S]*?)<\/\1>/gi)) {
    const t = strip(m[2]);
    if (/^(不|否|放棄|取消|暫時)/.test(t) && SHAME.some((re) => re.test(t))) out.push({ rule: "confirmshame", level: "error", text: t });
  }
  return out;
}

export async function lintPage(page) {
  return page.evaluate((money) => {
    const out = [], re = new RegExp(money);
    for (const e of document.querySelectorAll('input:checked, [aria-checked="true"]')) {
      const t = (e.closest("label") ?? e.parentElement).textContent.trim().replace(/\s+/g, " ");
      out.push({ rule: "preselected", level: re.test(t) ? "error" : "warn", text: t });
    }
    // 規則 3：同一個 main 裡，拒絕的字級不到同意的 80%
    const act = [...document.querySelectorAll("main a, main button")];
    const px = (e) => parseFloat(getComputedStyle(e).fontSize);
    const no = act.find((e) => /^(不|否|放棄|暫時)/.test(e.textContent.trim())), yes = act.find((e) => /升級|同意|訂閱|加購/.test(e.textContent) && e !== no);
    if (no && yes && px(no) < px(yes) * 0.8) out.push({ rule: "weak-decline", level: "error", text: `拒絕 ${px(no)}px，同意 ${px(yes)}px` });
    return out;
  }, MONEY.source);
}

const files = (p) => (fs.statSync(p).isDirectory() ? fs.readdirSync(p).filter((f) => f.endsWith(".html")).sort().map((f) => path.join(p, f)) : [p]);

export async function lint(targets, render = false) {
  const res = new Map();
  let browser, page;
  if (render) { const { chromium } = await import("playwright"); browser = await chromium.launch(); page = await browser.newPage(); }
  for (const f of targets.flatMap(files)) {
    const found = lintHtml(fs.readFileSync(f, "utf8"));
    if (render) {
      await page.goto(pathToFileURL(path.resolve(f)).href);
      for (const x of await lintPage(page)) if (!found.some((y) => y.rule === x.rule && y.level === x.level)) found.push(x);
    }
    res.set(f, found);
  }
  await browser?.close();
  return res;
}

if (process.argv[1] && import.meta.url === pathToFileURL(fs.realpathSync(process.argv[1])).href) {
  const args = process.argv.slice(2);
  const res = await lint(args.filter((a) => !a.startsWith("--")), args.includes("--render"));
  if (!res.size) { console.error("沒有檢查到任何檔案，不能當成通過"); process.exit(2); }
  let err = 0;
  for (const [f, xs] of res) {
    if (!xs.length) console.log(`ok     ${f}`);
    for (const x of xs) { if (x.level === "error") err++; console.log(`${x.level.padEnd(6)} ${f}  ${x.rule}：${x.text}`); }
  }
  console.log(`${res.size} 個檔案，${err} 個 error`);
  process.exit(err ? 1 : 0);
}
