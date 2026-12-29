// 讓 200 格的寬度都等於容器寬度的某個比例。讀和寫交錯，對比先讀完再寫。
import { trace } from "../tools/trace.ts";
import { serve } from "./serve.ts";

const html = `<!doctype html><meta charset="utf-8"><title>t</title><style>.cell { height: 4px; background: teal; }</style>
<div id="board">${'<div class="cell"></div>'.repeat(200)}</div>
<script>
  const cells = [...document.querySelectorAll(".cell")], board = document.querySelector("#board");
  function interleaved(n) { for (const c of cells) { const w = board.offsetWidth; c.style.width = w / n + "px"; } }
  function batched(n) { const w = board.offsetWidth; for (const c of cells) c.style.width = w / n + "px"; }
</script>`;

await serve({ "index.html": html }, async (browser, url) => {
  for (const [fn, name] of [["interleaved", "讀、寫、讀、寫……"], ["batched", "讀一次，再全部寫"]] as const) {
    const p = await browser.newPage();
    await p.goto(url);
    await p.waitForTimeout(150);
    const spans = await trace(p, () => p.evaluate(`(async () => { ${fn}(2); await new Promise((r) => requestAnimationFrame(() => setTimeout(r))); })()`));
    console.log(`${name.padEnd(8, "　")}  版面計算 ${String(spans.filter((s) => s.name === "Layout").length).padStart(3)} 次`);
    await p.close();
  }
});
