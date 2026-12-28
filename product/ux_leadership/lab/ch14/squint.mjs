// 瞇眼測試的程式版：截圖、模糊、量每個元件還剩多少對比。圖只留在記憶體，不寫檔。
// 用法：node ch14/squint.mjs [--blur 8] DIR…
import path from "node:path";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const args = process.argv.slice(2), i = args.indexOf("--blur");
const blur = i >= 0 ? Number(args.splice(i, 2)[1]) : 8;
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 900, height: 700 } }), lab = await browser.newPage();

for (const dir of args) {
  const srv = await start({ publicDir: path.resolve(dir) });
  await page.goto(srv.url + "/book.html");
  const boxes = await page.evaluate(() => {
    const pick = [["導覽列", "nav"], ["標題", "h1"], ["會議室（標籤）", 'label[for="room"]'], ["會議室（欄位）", "#room"], ["清空表單", "#clear"], ["訂會議室", "#submit"]];
    const text = (e) => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect(); }; // 標題與標籤量文字本身，不量整行
    return pick.map(([name, s]) => { const e = document.querySelector(s), b = /^(H1|LABEL)$/.test(e.tagName) ? text(e) : e.getBoundingClientRect(); return { name, x: b.x, y: b.y, w: b.width, h: b.height }; });
  });
  const png = (await page.screenshot()).toString("base64");
  const seen = await lab.evaluate(async ({ png, boxes, blur }) => {
    const img = new Image(); img.src = "data:image/png;base64," + png; await img.decode();
    const c = document.createElement("canvas"); c.width = img.width; c.height = img.height;
    const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.filter = `blur(${blur}px)`; g.drawImage(img, 0, 0);
    const lin = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return boxes.map((b) => {
      const d = g.getImageData(b.x, b.y, b.w, b.h).data; let sum = 0;
      for (let k = 0; k < d.length; k += 4) sum += 0.2126 * lin(d[k]) + 0.7152 * lin(d[k + 1]) + 0.0722 * lin(d[k + 2]);
      return { name: b.name, left: 1.05 / (sum / (d.length / 4) + 0.05) }; // 模糊後的平均亮度，對白底的對比
    });
  }, { png, boxes, blur });
  console.log(`${dir}（模糊 ${blur} px）`);
  for (const s of seen.sort((a, b) => b.left - a.left)) console.log(`  ${s.left.toFixed(2).padStart(5)}:1 ${"█".repeat(Math.round((s.left - 1) * 8)).padEnd(1)} ${s.name}`);
  await srv.close();
}
await browser.close();
