// 把計算丟給 Worker：主執行緒還順不順？搬資料過去要花多少？
import { serve } from "../ch02/serve.ts";

const page = `<!doctype html><meta charset="utf-8"><title>t</title>
<script>
  const worker = new Worker("/worker.js");
  const ask = (message, transfer = []) => new Promise((r) => { worker.onmessage = (e) => r(e.data); worker.postMessage(message, transfer); });
  async function smooth() {
    let frames = 0, on = true;
    const tick = () => { if (on) { frames++; requestAnimationFrame(tick); } };
    requestAnimationFrame(tick);
    await ask({ busy: 300 });
    on = false;
    return frames;
  }
  const rows = (n) => Array.from({ length: n }, (_, i) => ({ id: i, room: "taipei", title: "會議 " + i, date: "2026-12-02", start: "09:00", end: "10:00", owner: "yijun", bookedFor: null, version: 1 }));
  function cost(n) { // 只算 postMessage 這一行卡住主執行緒多久，取五次的中位數
    const data = rows(n), t = [];
    for (let i = 0; i < 5; i++) { const a = performance.now(); worker.postMessage(data); t.push(performance.now() - a); }
    return t.sort((a, b) => a - b)[2];
  }
  function transfer() {
    const buffer = new ArrayBuffer(8_000_000), before = buffer.byteLength;
    worker.postMessage(buffer, [buffer]);
    return { before, after: buffer.byteLength };
  }
</script>`;
const worker = `onmessage = (e) => { if (e.data.busy) { const end = performance.now() + e.data.busy; while (performance.now() < end); postMessage("done"); } };`;

await serve({ "index.html": page, "worker.js": worker }, async (browser, url) => {
  const p = await browser.newPage();
  await p.goto(url);
  const frames = (await p.evaluate("smooth()")) as number;
  if (!frames) throw new Error("一個畫面都沒有，量測無效");
  console.log(`Worker 算 300 毫秒，主執行緒同時畫了 ${frames} 個畫面`);
  for (const n of [1_000, 10_000, 100_000]) console.log(`複製 ${String(n).padStart(6)} 筆預約：主執行緒卡 ${((await p.evaluate(`cost(${n})`)) as number).toFixed(1)} ms`);
  const t = (await p.evaluate("transfer()")) as { before: number; after: number };
  console.log(`移交 ${t.before / 1e6} MB 的 ArrayBuffer：送出後，原本那份剩 ${t.after} 位元組`);
  const err = await p.evaluate(`(() => { try { worker.postMessage({ title: "週會", format: () => "" }); return "沒有錯"; } catch (e) { return e.name + ": " + e.message; } })()`);
  console.log(`送一個含有函式的物件：${err}`);
});
