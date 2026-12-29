// 為什麼 axe 在訂房頁回報 0 個違規？看它對每個輸入欄做了哪些檢查、哪一項讓它過關。
import { createRequire } from "node:module";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";
const require = createRequire(import.meta.url);
const srv = await start({ latency: 0 });
const browser = await chromium.launch();
const page = await browser.newPage();
await page.goto(srv.url + "/book.html");
await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
const r = await page.evaluate(() => axe.run());
console.log(`違規 ${r.violations.length} 條、通過 ${r.passes.length} 條、需要人工判斷 ${r.incomplete.length} 條`);
const label = r.passes.find((x) => x.id === "label");
const why = label.nodes.flatMap((n) => n.any.map((c) => c.id));
console.log(`label 規則通過 ${label.nodes.length} 個欄位，過關理由：${[...new Set(why)].join("、")}`);
const touched = [...r.violations, ...r.passes, ...r.incomplete].flatMap((x) => x.nodes.map((n) => [x.id, n.target.join(" ")])).filter(([, t]) => t.startsWith("#room"));
console.log(`碰過 #room（自製下拉）的規則：${touched.map(([i]) => i).join("、") || "沒有"}`);
await browser.close();
await srv.close();
