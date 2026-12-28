// 無障礙樹快照：瀏覽器交給輔助科技的內容，存成文字，之後每次比對。
// 用法：node ch32/tree.mjs                印出會議室頁修改前後的差別，並比對存檔
//       node ch32/tree.mjs --update       把 ch32/public 現在的樣子存成新的基準（存之前要有人讀過）
import fs from "node:fs";
import path from "node:path";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";
import { STATES, visit, tree } from "./lib.mjs";

const DIR = path.join(import.meta.dirname, "tree");
export const saved = (name) => fs.readFileSync(path.join(DIR, `${name.replace("：", "-")}.yml`), "utf8");
// 逐行比較，列出少掉與多出來的行
export function diff(a, b) {
  const x = a.split("\n"), y = b.split("\n"), minus = (p, q) => { const left = [...q]; return p.filter((l) => { const i = left.indexOf(l); if (i < 0) return true; left.splice(i, 1); return false; }); };
  return [...minus(x, y).map((l) => `- ${l.trim()}`), ...minus(y, x).map((l) => `+ ${l.trim()}`)];
}

if (import.meta.main) {
  const browser = await chromium.launch(), page = await browser.newPage();
  const neu = await start({ publicDir: "ch32/public", latency: 0 }), old = await start({ publicDir: "ch13/public", latency: 0 });
  if (process.argv.includes("--update")) {
    fs.mkdirSync(DIR, { recursive: true });
    for (const name of Object.keys(STATES)) { await visit(page, neu.url, name); fs.writeFileSync(path.join(DIR, `${name.replace("：", "-")}.yml`), await tree(page)); }
    console.log(`存了 ${Object.keys(STATES).length} 份，請讀過差異再提交`);
  } else {
    for (const [label, srv] of [["改之前", old], ["改之後", neu]]) {
      await visit(page, srv.url, "會議室：找不到");
      console.log(`[會議室，搜尋「視訊」] ${label}`);
      console.log((await page.locator("main").ariaSnapshot()).split("\n").map((l) => `  ${l}`).join("\n"));
    }
    let bad = 0;
    for (const name of Object.keys(STATES)) { await visit(page, neu.url, name); const d = diff(saved(name), await tree(page)); if (d.length) { bad++; console.log(name, d.join("\n  ")); } }
    console.log(`[比對存檔] ${Object.keys(STATES).length} 份快照，${bad} 份不同`);
    process.exitCode = bad ? 1 : 0;
  }
  await browser.close(); await neu.close(); await old.close();
}
