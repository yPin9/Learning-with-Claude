// 什麼時候開始下載：按下去才開始，還是快要按時先開始；切出去的檔案自己還有依賴時，要不要多等一波。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { start } from "../server/api.ts";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage, withBrowser } from "../tools/stage.ts";
import { bundle, type Files } from "./bundle.ts";

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const app = await buildApp({ overlays: ["ch35/app"] });
try {
  const waited: number[] = [];
  for (const ahead of [0, 600]) {
    await stage({ built: app }, async ({ page }) => {
      await page.locator(".block").first().waitFor();
      let asked = 0;
      await page.route((u) => u.pathname.includes("/report-"), async (r) => { asked++; await sleep(400); await r.continue(); });
      if (ahead) { await page.locator("#report").hover(); await sleep(ahead); }
      // 時間在頁面裡量，免得把測試工具自己的等待算進去。
      await page.evaluate(() => {
        document.addEventListener("click", () => { const t = performance.now(); new MutationObserver((_, o) => { if (document.querySelector("#report-text")) { document.body.dataset.wait = String(performance.now() - t); o.disconnect(); } }).observe(document.body, { subtree: true, childList: true }); }, { capture: true, once: true });
      });
      await page.locator("#report").click();
      await page.locator("body[data-wait]").waitFor();
      waited.push(Number(await page.locator("body").getAttribute("data-wait")));
      console.log(`${ahead ? "滑鼠先停在按鈕上 0.6 秒再按" : "直接按"}：等了${waited.at(-1)! < 200 ? "不到 0.2" : `約 ${(waited.at(-1)! / 1000).toFixed(1)}`} 秒，下載 ${asked} 次`);
      check("只下載一次", asked === 1);
    });
  }
  check("先開始下載，按的時候就不用等", waited[1]! < waited[0]! / 2);
} finally { app.cleanup(); }

// 兩個頁面都用到 table.js，它會自成一個檔。table.js 裡放一點內容，免得被併掉。
const files: Files = {
  "main.js": `week.onclick = () => import("./week.js").then((m) => m.show()); month.onclick = () => import("./month.js").then((m) => m.show());`,
  "week.js": `import { table } from "./table.js"; export const show = () => { out.textContent = table("週報"); };`,
  "month.js": `import { table } from "./table.js"; export const show = () => { out.textContent = table("月報"); };`,
  "table.js": `export const table = (name) => \`\${name}：\${document.title}\`;`,
};
const waves: number[] = [];
for (const [name, modulePreload] of [["Vite 預設", { polyfill: false }], ["關掉 modulePreload", false]] as const) {
  const { chunks } = await bundle(files, { config: { build: { modulePreload } } }), dir = fs.mkdtempSync(path.join(os.tmpdir(), "felab-35-"));
  for (const c of chunks) { fs.mkdirSync(path.join(dir, path.dirname(c.fileName)), { recursive: true }); fs.writeFileSync(path.join(dir, c.fileName), c.code); }
  fs.writeFileSync(path.join(dir, "index.html"), `<!doctype html><meta charset="utf-8"><title>報表</title><button id="week">週</button><button id="month">月</button><p id="out"></p><script type="module" src="/${chunks.find((c) => c.isEntry)!.fileName}"></script>`);
  const server = await start({ publicDir: dir, async handler(req) { if (req.url?.endsWith(".js")) await sleep(150); return false; } });
  try {
    await withBrowser(async (browser) => {
      const page = await browser.newPage();
      page.setDefaultTimeout(8000);
      await page.goto(server.url, { waitUntil: "load" });
      await page.evaluate(() => performance.clearResourceTimings());
      await page.locator("#week").click();
      await page.getByText("週報：報表").waitFor();
      const got = await page.evaluate(() => (performance.getEntriesByType("resource") as PerformanceResourceTiming[]).filter((r) => r.name.endsWith(".js")).map((r) => ({ name: r.name.split("/").at(-1)!.replace(/-[\w-]{8}\.js$/, ".js"), start: r.startTime, end: r.responseEnd })).sort((a, b) => a.start - b.start));
      if (got.length < 2) throw new Error(`只看到 ${got.length} 個請求，共用的檔案沒有分出來`);
      const groups: { names: string[]; end: number }[] = [];
      for (const r of got) { const last = groups.at(-1); if (!last || r.start >= last.end) groups.push({ names: [r.name], end: r.end }); else if (!last.names.includes(r.name)) last.names.push(r.name); }
      waves.push(groups.length);
      console.log(`\n${name}：按「週」之後 ${groups.length} 波（${groups.map((g) => g.names.join("＋")).join(" → ")}）`);
    });
  } finally { await server.close(); fs.rmSync(dir, { recursive: true, force: true }); }
}
check("預載清單讓兩個檔案一起下載", waves[0] === 1 && waves[1] === 2);
finish();
