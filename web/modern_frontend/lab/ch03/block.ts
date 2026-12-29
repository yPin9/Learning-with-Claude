// 30 塊、每塊 10 毫秒的計算。用不同方法「讓出」，看途中的點擊等到第幾塊才輪到，以及期間畫了幾個畫面。
import { serve } from "../ch02/serve.ts";

const page = `<!doctype html><meta charset="utf-8"><title>t</title><button id="b" style="width:200px;height:80px">點我</button>
<script>
  const chunk = () => { const end = performance.now() + 10; while (performance.now() < end); };
  const yields = {
    none: null,
    promise: () => Promise.resolve(),
    timeout: () => new Promise((r) => setTimeout(r)),
    scheduler: () => scheduler.yield(),
  };
  let done = 0, frames = 0, running = false, clicked = null;
  document.querySelector("#b").addEventListener("click", () => { clicked ??= done; });
  const tick = () => { if (running) { frames++; requestAnimationFrame(tick); } };
  async function run(how) {
    const wait = yields[how];
    done = frames = 0; clicked = null; running = true;
    const start = performance.now();
    requestAnimationFrame(tick);
    for (let i = 0; i < 30; i++) { chunk(); done++; if (wait) await wait(); }
    running = false;
    const result = { frames, ms: performance.now() - start };
    await new Promise((r) => setTimeout(r, 200)); // 讓排隊中的點擊有機會進來
    return { ...result, clicked };
  }
</script>`;

await serve({ "index.html": page }, async (browser, url) => {
  const p = await browser.newPage();
  await p.goto(url);
  for (const [how, name] of [["none", "不切"], ["promise", "await Promise"], ["timeout", "setTimeout"], ["scheduler", "scheduler.yield"]] as const) {
    const result = p.evaluate(`run("${how}")`) as Promise<{ frames: number; ms: number; clicked: number | null }>;
    await new Promise((r) => setTimeout(r, 60)); // 工作開始一會兒之後才點
    await p.mouse.click(60, 40);
    const { frames, ms, clicked } = await result;
    if (clicked === null) throw new Error("點擊沒有送達，量測無效");
    console.log(`${name.padEnd(16)} 點擊在第 ${String(clicked).padStart(2)} 塊做完後處理，途中畫了 ${String(frames).padStart(2)} 個畫面，全部做完 ${ms.toFixed(0)} ms`);
  }
});
