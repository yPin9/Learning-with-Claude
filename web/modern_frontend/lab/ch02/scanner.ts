// 預載掃描器：主要的解析卡在 a.js 時，後面的檔案有沒有先去下載？
import { serve } from "./serve.ts";

const html = (rest: string) => `<!doctype html><meta charset="utf-8"><title>t</title><script src="/a.js?wait=500"></script>${rest}<h1>排程板</h1>`;
await serve({
  "a.js": "",
  "b.js": "",
  "tag.html": html(`<script src="/b.js"></script>`),
  "inject.html": html(`<script>const s = document.createElement("script"); s.src = "/b.js"; document.head.append(s);</script>`),
}, async (browser, url) => {
  for (const [file, name] of [["tag.html", "b.js 寫在 HTML 裡"], ["inject.html", "b.js 由程式插入"]] as const) {
    const p = await browser.newPage();
    await p.goto(`${url}/${file}`, { waitUntil: "load" });
    const t = await p.evaluate(() => {
      const get = (n: string) => performance.getEntriesByType("resource").find((r) => r.name.includes(n)) as PerformanceResourceTiming | undefined;
      const a = get("/a.js"), b = get("/b.js");
      return a && b ? { aEnd: a.responseEnd, bStart: b.startTime } : null;
    });
    if (!t) throw new Error("沒有錄到兩個請求，量測無效");
    console.log(`${name}：b.js 在 a.js 下載${t.bStart < t.aEnd ? "途中就開始" : "完才開始"}`);
    await p.close();
  }
});
