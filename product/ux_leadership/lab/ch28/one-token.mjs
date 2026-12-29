// 改一個語意 token，量四頁裡有多少元素跟著變；再示範兩個 token 救不了的情況。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";
import { buildSite } from "./site.mjs";

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ch28-"));
const tokenDir = path.join(tmp, "tokens"), dir = path.join(tmp, "site");
fs.cpSync(path.join(import.meta.dirname, "tokens"), tokenDir, { recursive: true }); fs.mkdirSync(dir);
const browser = await chromium.launch(), page = await browser.newPage();
const srv = await start({ publicDir: dir });
const PAGES = ["book", "book-error", "mine", "rooms"];
const styles = async () => {
  const out = {};
  for (const p of PAGES) {
    await page.goto(`${srv.url}/${p}.html`);
    out[p] = await page.locator("body *").evaluateAll((es) => es.map((e) => { const s = getComputedStyle(e); return [s.color, s.backgroundColor, s.borderTopColor].join("|"); }));
  }
  return out;
};

await buildSite(dir, { tokenDir });
const before = await styles();
const file = path.join(tokenDir, "semantic.light.tokens.json");
const src = fs.readFileSync(file, "utf8");
fs.writeFileSync(file, src.replace('"action": { "$value": "{palette.blue-600}"', '"action": { "$value": "{palette.red-700}"'));
const lines = src.split("\n").filter((l, i) => l !== fs.readFileSync(file, "utf8").split("\n")[i]).length;
await buildSite(dir, { tokenDir });
const after = await styles();
console.log(`[改一個 token] color.action 由 blue-600 改成 red-700，token 檔改了 ${lines} 行，元件與頁面 0 行`);
for (const p of PAGES) console.log(`  ${p.padEnd(10)} ${after[p].filter((s, i) => s !== before[p][i]).length} 個元素變色`);

console.log("[只讓一個區塊變暗] 把 data-theme 放在 <main>，選擇器也改成允許任何元素");
fs.writeFileSync(file, src); await buildSite(dir, { tokenDir });
const css = path.join(dir, "tokens.css");
fs.writeFileSync(css, fs.readFileSync(css, "utf8").replace(':root[data-theme="dark"]', '[data-theme="dark"]'));
await page.goto(`${srv.url}/book.html`);
await page.evaluate(() => { document.querySelector("main").dataset.theme = "dark"; });
const [sem, comp] = await page.locator("main").evaluate((e) => ["--color-action", "--button-primary-background"].map((v) => getComputedStyle(e).getPropertyValue(v)));
console.log(`  main 上的 --color-action＝${sem}；--button-primary-background＝${comp}`);

console.log("[沒列進 pairs.json 的組合] 有人把次要文字放在 action 底色上");
await page.goto(`${srv.url}/book.html`);
await page.evaluate(() => { document.querySelector("main").insertAdjacentHTML("beforeend", '<p style="background:var(--color-action);color:var(--color-text-muted)">限時優惠</p>'); });
await page.addScriptTag({ path: createRequire(import.meta.url).resolve("axe-core/axe.min.js") });
const v = await page.evaluate(async () => (await axe.run()).violations.map((x) => `${x.id}：${x.nodes[0].any[0].data.contrastRatio}:1`));
console.log(`  兩個都是合法 token；axe 掃畫面：${v.join("、")}`);

await srv.close(); await browser.close(); fs.rmSync(tmp, { recursive: true });
