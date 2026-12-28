// 分組、對齊、字級、行長、按鈕層級：把「看起來亂」換成量得到的數字。用法：node ch14/layout.mjs DIR…
import path from "node:path";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1000, height: 900 } });
for (const dir of process.argv.slice(2)) {
  const srv = await start({ publicDir: path.resolve(dir) });
  await page.goto(srv.url + "/book.html");
  const m = await page.evaluate(() => {
    const box = (e) => e.getBoundingClientRect(), css = (e) => getComputedStyle(e), px = (n) => Math.round(n);
    const own = (e) => [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    const out = {}, label = document.querySelector('label[for="date"]');
    if (label) {
      const field = document.querySelector("#date"), before = document.querySelector("#title");
      out.分組 = `「日期」標籤離自己的欄位 ${px(box(field).top - box(label).bottom)} px，離上一欄 ${px(box(label).top - box(before).bottom)} px`;
    } else {
      const f = [...document.querySelectorAll("form input")];
      out.分組 = `沒有標籤；相鄰兩欄都差 ${px(box(f[2]).top - box(f[0]).bottom)} px`;
    }
    const all = [...document.querySelectorAll("main *")].filter((e) => box(e).width && css(e).visibility === "visible");
    out.字級 = [...new Set(all.filter(own).map((e) => css(e).fontSize))].sort().join("、");
    out.左緣 = `${new Set([...document.querySelectorAll("main h1, main label, main input, main select, main .select, main button")].map((e) => px(box(e).left))).size} 種`;
    const b = [...document.querySelectorAll("main .btn")], [x, y] = b.map(box);
    out.按鈕 = b.map((e) => `${e.textContent}（底 ${css(e).backgroundColor}）`).join(" → ") + `，相距 ${px(y.left - x.right)} px`;
    out.主要按鈕 = `${new Set(b.map((e) => css(e).backgroundColor + css(e).color)).size === 1 ? "分不出來" : b.filter((e) => e.matches(".primary")).map((e) => e.textContent).join("、")}`;
    return out;
  });
  // 行長：在首頁放一段 120 字的中文，數第一行有幾個字
  await page.goto(srv.url + "/");
  m.行長 = await page.evaluate(() => {
    const p = document.createElement("p"); p.textContent = "預".repeat(120); document.querySelector("main").append(p);
    const r = document.createRange(), t = p.firstChild; let n = 0, top;
    for (; n < 120; n++) { r.setStart(t, n); r.setEnd(t, n + 1); const y = r.getBoundingClientRect().top; top ??= y; if (y > top + 2) break; }
    return `一行 ${n} 字，行高 ${(parseFloat(getComputedStyle(p).lineHeight) / parseFloat(getComputedStyle(p).fontSize)).toFixed(1)} 倍`;
  });
  console.log(dir);
  for (const [k, v] of Object.entries(m)) console.log(`  ${k}：${v}`);
  await srv.close();
}
await browser.close();
