// 四頁的 color-contrast：改前與改後。只看這一條規則，並印出是哪個元素。
import path from "node:path";
import { createRequire } from "node:module";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const axe = createRequire(import.meta.url).resolve("axe-core/axe.min.js");
const browser = await chromium.launch(), page = await browser.newPage();
for (const dir of process.argv.slice(2)) {
  const srv = await start({ publicDir: path.resolve(dir) }), hits = [];
  for (const f of ["index", "book", "mine", "rooms", "upgrade"]) {
    await page.goto(`${srv.url}/${f}.html`, { waitUntil: "networkidle" });
    await page.addScriptTag({ path: axe });
    const nodes = await page.evaluate(async () => (await axe.run({ runOnly: { type: "rule", values: ["color-contrast"] } })).violations.flatMap((v) => v.nodes.map((n) => { const e = document.querySelector(n.target[0]); return `「${e.textContent.trim().slice(0, 10)}」${n.any[0].data.contrastRatio}:1，字 ${getComputedStyle(e).fontSize}`; })));
    hits.push(...nodes.map((n) => `${f}.html ${n}`));
  }
  console.log(`${dir}：對比不足 ${hits.length} 處${hits.length ? "" : "（五頁都掃過）"}`);
  for (const h of hits) console.log(`  ${h}`);
  await srv.close();
}
await browser.close();
