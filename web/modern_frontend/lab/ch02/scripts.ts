// 同一支慢腳本（下載要 600 毫秒），放在五個不同的位置。比先後順序，不比毫秒。
import { serve } from "./serve.ts";

const SLOW = "/slow.js?wait=600";
// 每一頁都先裝好記錄器，記下首次繪製、DOMContentLoaded、腳本執行各在什麼時候。
const page = (head: string, tail = "") => `<!doctype html><meta charset="utf-8"><title>t</title>
<script>
  window.log = [];
  const paint = (l) => { for (const e of l.getEntries()) if (e.name === "first-contentful-paint") log.push(["首次繪製", e.startTime]); };
  new PerformanceObserver(paint).observe({ type: "paint", buffered: true });
  addEventListener("DOMContentLoaded", () => log.push(["DOMContentLoaded", performance.now()]));
</script>
${head}
<h1>排程板</h1><p id="last">Taipei、Tokyo、Seoul</p>
${tail}`;

const CASES: [string, string][] = [
  ["<head> 裡，什麼都不加", page(`<script src="${SLOW}"></script>`)],
  ["<body> 最後", page("", `<script src="${SLOW}"></script>`)],
  ["<head> 裡加 defer", page(`<script defer src="${SLOW}"></script>`)],
  ['<head> 裡加 type="module"', page(`<script type="module" src="${SLOW}"></script>`)],
  ["<head> 裡加 async", page(`<script async src="${SLOW}"></script>`)],
  ["樣式表很慢，後面有一行行內腳本", page(`<link rel="stylesheet" href="/slow.css?wait=600"><script>log.push(["行內腳本執行", performance.now()]);</script>`)],
  ['樣式表很慢，但標了 media="print"', page(`<link rel="stylesheet" media="print" href="/slow.css?wait=600"><script>log.push(["行內腳本執行", performance.now()]);</script>`)],
];

const files: Record<string, string> = {
  "slow.js": 'log.push([`腳本執行（${document.querySelector("#last") ? "看得到" : "看不到"}內文）`, performance.now()]);\n',
  "slow.css": "h1 { color: teal }\n",
};
CASES.forEach(([, html], i) => { files[`${i}.html`] = html; });

type Log = [what: string, at: number][];
await serve(files, async (browser, url) => {
  for (const [i, [name]] of CASES.entries()) {
    const p = await browser.newPage();
    await p.goto(`${url}/${i}.html`, { waitUntil: "load" });
    await p.waitForFunction(() => (globalThis as unknown as { log: Log }).log.length === 3, null, { timeout: 5000 }); // 少一個事件就失敗
    const log = await p.evaluate(() => (globalThis as unknown as { log: Log }).log);
    const steps = log.sort((a, b) => a[1] - b[1]).map(([what, t]) => what + (t >= 600 ? "*" : ""));
    console.log(`${name}\n    ${steps.join(" → ")}`);
    await p.close();
  }
  console.log("* 要等那個 600 毫秒的檔案下載完");
});
