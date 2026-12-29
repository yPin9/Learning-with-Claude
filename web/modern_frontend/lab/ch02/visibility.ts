// 1000 列的預約清單從隱藏變成顯示，數版面計算處理了多少個物件（每列有好幾個）。
import { trace } from "../tools/trace.ts";
import { serve } from "./serve.ts";

const rows = Array.from({ length: 1000 }, (_, i) => `<div class="row"><b>會議 ${i + 1}</b> <span>Taipei</span> <span>怡君</span></div>`).join("");
const html = (css: string) => `<!doctype html><meta charset="utf-8"><title>t</title><style>.row { padding: 8px; ${css} }</style><main hidden>${rows}</main>`;
await serve({
  "plain.html": html(""),
  "cv.html": html("content-visibility: auto;"),
  "cvsize.html": html("content-visibility: auto; contain-intrinsic-size: auto 22px;"),
}, async (browser, url) => {
  for (const [file, name] of [["plain.html", "不加"], ["cv.html", "content-visibility: auto"], ["cvsize.html", "再加 contain-intrinsic-size"]] as const) {
    const p = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    await p.goto(`${url}/${file}`);
    await p.waitForTimeout(150);
    const spans = await trace(p, async () => {
      await p.evaluate(() => { document.querySelector("main")!.hidden = false; });
      await p.waitForTimeout(200);
    });
    const layouts = spans.filter((s) => s.name === "Layout").map((s) => (s.args?.beginData as { dirtyObjects?: number } | undefined)?.dirtyObjects ?? 0);
    const sum = layouts.reduce((a, b) => a + b, 0);
    if (!sum) throw new Error("沒有錄到版面計算的物件數，量測無效");
    const height = await p.evaluate(() => document.documentElement.scrollHeight);
    console.log(`${name}：重算 ${sum} 個物件，頁面高度 ${height} px`);
    await p.close();
  }
});
