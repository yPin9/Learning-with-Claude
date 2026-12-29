// 兩個獨立建置的前端放進同一頁：大小、共享一份 React、獨立部署、其中一個壞掉、混用兩份 React。
import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import type { Browser } from "@playwright/test";
import { start } from "../server/api.ts";
import { withBrowser } from "../tools/stage.ts";
import { front, single, sizes, vendor } from "./build.ts";

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ch43-micro-"));
const dir = (n: string) => { const d = path.join(tmp, n); fs.mkdirSync(d, { recursive: true }); return d; };
const page = (map: Record<string, string>, script: string) => `<!doctype html><meta charset="utf-8"><div id="board"></div><div id="report"></div>
<script type="importmap">${JSON.stringify({ imports: map })}</script>
<script type="module">${script}</script>`;
const BOTH = `import { mount as board } from "board"; import { mount as report } from "report"; board(document.querySelector("#board")); report(document.querySelector("#report"));`;
const EACH = `for (const name of ["board", "report"]) import(name).then((m) => m.mount(document.querySelector("#" + name)), () => { document.querySelector("#" + name).textContent = "這一塊暫時無法使用"; });`;
const kB = (n: number) => `${(n / 1000).toFixed(1)} kB`;
const hash = (f: string) => createHash("sha256").update(fs.readFileSync(f)).digest("hex").slice(0, 8);

async function look(browser: Browser, d: string, file = "index.html"): Promise<{ text: string; errors: string[]; reacts: number }> {
  const server = await start({ publicDir: d }), p = await browser.newPage(), errors: string[] = [];
  p.on("pageerror", (e) => errors.push(e.message));
  try {
    await p.goto(`${server.url}/${file}`);
    await p.waitForFunction(() => document.body.innerText.trim() !== "", undefined, { timeout: 1500 }).catch(() => {});
    const tokyo = p.getByRole("button", { name: "Tokyo" });
    if (await tokyo.count()) { await tokyo.click(); await p.waitForTimeout(50); }
    const reacts = await p.evaluate(() => performance.getEntriesByType("resource").filter((r) => r.name.endsWith(".js")).length);
    return { text: (await p.locator("body").innerText()).replace(/\s+/g, " ").trim() || "（空白）", errors, reacts };
  } finally { await p.close(); await server.close(); }
}

try {
  const one = dir("one"), own = dir("own"), shared = dir("shared");
  await single(one);
  await front("board", own, false); await front("report", own, false);
  const react = await vendor(shared);
  await front("board", shared, true); await front("report", shared, true);
  const local = { board: "./board.js", report: "./report.js" };
  fs.writeFileSync(path.join(one, "index.html"), page({}, `import { start } from "./app.js"; start();`));
  fs.writeFileSync(path.join(own, "index.html"), page(local, BOTH));
  fs.writeFileSync(path.join(shared, "index.html"), page({ ...react, ...local }, BOTH));
  fs.writeFileSync(path.join(shared, "each.html"), page({ ...react, ...local }, EACH));

  await withBrowser(async (browser) => {
    for (const [name, d] of [["一個 app", one], ["兩個前端，各包一份 React", own], ["兩個前端，import map 共享 React", shared]] as const) {
      const list = sizes(d), r = await look(browser, d);
      if (r.errors.length || !r.text.includes("使用率：Tokyo")) throw new Error(`${name} 沒有正常運作：${r.text} ${r.errors.join()}`);
      console.log(`${name}：${kB(list.reduce((n, f) => n + f.gzip, 0))}，${r.reacts} 個檔案；畫面「${r.text}」`);
      console.log(`  ${list.map((f) => `${f.name.replace(/-[\w-]{8}\.js$/, "-*.js")} ${kB(f.gzip)}`).join("、")}`);
    }

    // 只重新部署乙組
    const files = ["react.js", "board.js", "report.js"], before = files.map((f) => hash(path.join(shared, f)));
    const src = path.join(shared, "report.js"), old = fs.readFileSync(src, "utf8");
    if (!old.includes("使用率：")) throw new Error("建置產物裡找不到要換的字");
    fs.writeFileSync(src, old.replace("使用率：", "本週使用率："));
    const changed = files.filter((f, i) => hash(path.join(shared, f)) !== before[i]);
    console.log(`只重新部署 report：變動的檔案 ${changed.join("、")}；畫面「${(await look(browser, shared)).text}」`);

    // 乙組的檔案不見了
    fs.rmSync(src);
    for (const [name, file] of [["靜態匯入", "index.html"], ["各自 import() 並接住", "each.html"]] as const) console.log(`report.js 不見，${name}：畫面「${(await look(browser, shared, file)).text}」`);

    // 把乙組「包了自己那份 React」的元件，交給甲組的 React 渲染
    fs.writeFileSync(path.join(own, "mixed.html"), page(local, `import { mount } from "board"; import { Report } from "report"; mount(document.querySelector("#board"), { $$typeof: Symbol.for("react.transitional.element"), type: Report, key: null, ref: null, props: {} });`));
    const mixed = await look(browser, own, "mixed.html");
    if (!mixed.errors.length) throw new Error("混用兩份 React 應該要壞掉");
    console.log(`甲組的 React 渲染乙組的元件（兩份 React）：畫面「${mixed.text}」\n  ${mixed.errors[0]}`);
    fs.writeFileSync(src, old);
    fs.writeFileSync(path.join(shared, "mixed.html"), page({ ...react, ...local }, `import { createElement } from "react"; import { mount } from "board"; import { Report } from "report"; mount(document.querySelector("#board"), createElement(Report));`));
    const good = await look(browser, shared, "mixed.html");
    console.log(`同樣的組合，共享一份 React：畫面「${good.text}」，${good.errors.length} 個錯誤`);
  });
} finally { fs.rmSync(tmp, { recursive: true, force: true }); }
