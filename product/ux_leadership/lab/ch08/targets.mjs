// 量「個人單據」頁 ✎／✕ 的大小與間距，算 Fitts 難度，並對照 WCAG 2.2 的 2.5.8。
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const srv = await start();
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1000, height: 700 } });
const FIX = ".icon { min-width: 32px; min-height: 32px; } .icon + .icon { margin-left: 16px; }";
const mid = (b) => ({ x: b.x + b.width / 2, y: b.y + b.height / 2 });
const dist = (p, q) => Math.hypot(p.x - q.x, p.y - q.y);
// 圓心 c、半徑 12 的圓有沒有碰到矩形 b
const hits = (c, b) => dist(c, { x: Math.min(Math.max(c.x, b.x), b.x + b.width), y: Math.min(Math.max(c.y, b.y), b.y + b.height) }) < 12;
const small = (b) => b.width < 24 || b.height < 24;

async function measure(label, css) {
  await page.goto(srv.url + "/mine.html");
  await page.waitForSelector("#rows tr");
  if (css) await page.addStyleTag({ content: css });
  const row = page.locator("#rows tr").first();
  const from = mid(await row.locator("td").first().boundingBox());
  const all = await page.locator("#rows .icon").evaluateAll((e) => e.map((x) => x.getBoundingClientRect().toJSON()));
  console.log(`[${label}]`);
  all.slice(0, 2).forEach((b, i) => {
    const A = dist(from, mid(b)), W = Math.min(b.width, b.height), ID = Math.log2(A / W + 1);
    const others = all.filter((x) => x !== b);
    const clash = others.some((o) => (small(o) ? dist(mid(b), mid(o)) < 24 : false) || hits(mid(b), o));
    const wcag = !small(b) ? "通過（尺寸夠）" : clash ? "不通過（太小，24 px 圓又碰到鄰居）" : "通過（靠間距例外）";
    console.log(`  ${"✎✕"[i]}  ${b.width.toFixed(1)}×${b.height.toFixed(1)} px  距離 ${A.toFixed(0)}  ID ${ID.toFixed(2)} bits  2.5.8：${wcag}`);
  });
  const gap = all[1].x - (all[0].x + all[0].width);
  console.log(`  ✎ 與 ✕ 邊緣相距 ${gap.toFixed(1)} px，中心相距 ${dist(mid(all[0]), mid(all[1])).toFixed(1)} px`);
  return { w: all[1].width, near: all[1].x - mid(all[0]).x };
}
const now = await measure("現行版");
const fix = await measure("放大並拉開", FIX);

// 想按 ✎、落點左右飄（常態分布，標準差 s px）時，水平方向落進 ✕ 的機率
const cdf = (z) => { let s = 0; const n = 2000, lo = -8; for (let i = 0; i < n; i++) { const x = lo + ((z - lo) * (i + 0.5)) / n; s += Math.exp(-x * x / 2); } return (s * (z - lo)) / n / Math.sqrt(2 * Math.PI); };
const slip = ({ near, w }, s) => cdf((near + w) / s) - cdf(near / s);
console.log("[想按 ✎ 卻落在 ✕ 的機率，標準差是假設值]");
for (const s of [4, 8, 12]) console.log(`  標準差 ${String(s).padStart(2)} px：現行版 ${(slip(now, s) * 100).toFixed(1)}%，放大並拉開 ${(slip(fix, s) * 100).toFixed(2)}%`);
await browser.close();
await srv.close();
