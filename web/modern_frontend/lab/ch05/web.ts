// 不打包，讓瀏覽器直接載入 ch05/web 的模組。每個檔案固定延遲 200 毫秒，看請求是不是一個等一個。
import fs from "node:fs";
import path from "node:path";
import type { Page } from "@playwright/test";
import { start } from "../server/api.ts";
import { withBrowser } from "../tools/stage.ts";

const dir = path.join(import.meta.dirname, "web");
const html = fs.readFileSync(path.join(dir, "index.html"), "utf8");
const preload = ["/main.js?wait=200", "/board.js?wait=200", "/domain.js?wait=200"].map((u) => `<link rel="modulepreload" href="${u}">`).join("");
const pages: Record<string, string> = {
  "/plain": html,
  "/preload": html.replace('<script type="module"', `${preload}<script type="module"`),
  "/nomap": html.replace(/<script type="importmap">[\s\S]*?<\/script>/, ""),
};
const server = await start({ publicDir: dir, handler: (req, res) => {
  const body = pages[req.url ?? ""];
  if (!body) return false;
  res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
  res.end(body);
  return true;
} });
/** 把請求分成「波」：在前一波全部下載完之後才開始的，算下一波。 */
async function waves(page: Page): Promise<string[]> {
  const list = await page.evaluate(() => (performance.getEntriesByType("resource") as PerformanceResourceTiming[])
    .filter((r) => r.name.includes(".js")).map((r) => ({ name: new URL(r.name).pathname.slice(1), start: r.startTime, end: r.responseEnd })).sort((a, b) => a.start - b.start));
  if (!list.length) throw new Error("沒有錄到任何模組請求，量測無效");
  const out: { names: string[]; end: number }[] = [];
  for (const r of list) {
    const last = out.at(-1);
    if (!last || r.start >= last.end) out.push({ names: [r.name], end: r.end });
    else { last.names.push(r.name); last.end = Math.min(last.end, r.end); }
  }
  return out.map((w) => w.names.join("＋"));
}
try {
  await withBrowser(async (browser) => {
    const page = await browser.newPage(), errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    for (const [url, name] of [["/plain", "直接載入"], ["/preload", "加上 modulepreload"]] as const) {
      await page.goto(server.url + url, { waitUntil: "load" });
      const w = await waves(page);
      console.log(`${name}：${w.length} 波（${w.join(" → ")}）`);
    }
    console.log(`畫面：${(await page.locator("#list li").allInnerTexts()).join("、")}`);
    const seen = () => page.evaluate(() => performance.getEntriesByType("resource").some((r) => r.name.includes("report.js")));
    const before = await seen();
    await page.locator("#report").click();
    await page.getByText("今天可用").waitFor();
    console.log(`report.js：按之前${before ? "已" : "沒有"}下載，按之後${(await seen()) ? "有" : "沒有"}；${await page.locator("#report").innerText()}`);
    console.log(`domain.js 被兩個檔案匯入，執行了 ${await page.evaluate("domainRuns")} 次`);
    await page.goto(`${server.url}/nomap`, { waitUntil: "load" });
    console.log(`拿掉 import map：${errors.at(-1) ?? "沒有錯誤"}`);
  });
} finally { await server.close(); }
