import { withBrowser } from "../tools/stage.ts";
import { assemble } from "./assemble.ts";
import { run } from "./checks.ts";
import { start } from "./legacy/server.mjs";

const steps: [string, string | null][] = [["舊版", null], ["直接裝進去", "naive"], ["一欄一座島", "1"], ["整張表單", "2"]];
const results: Map<string, boolean>[] = [], sizes: string[] = [];
await withBrowser(async (browser) => {
  for (const [, step] of steps) {
    const site = await assemble(step), server = await start({ publicDir: site.dir, latency: 0 });
    try { results.push(await run(await browser.newPage(), server.url)); sizes.push(`${(site.js / 1000).toFixed(1)} kB`); }
    finally { await server.close(); site.cleanup(); }
  }
});
console.log(["行為", ...steps.map(([n]) => n)].join("｜"));
for (const name of results[0]!.keys()) console.log([name, ...results.map((r) => (r.get(name) ? "通過" : "失敗"))].join("｜"));
console.log(["這一頁的 JavaScript（gzip）", ...sizes].join("｜"));
const all = (i: number) => [...results[i]!.values()].every(Boolean);
if (!all(0) || all(1) || !all(2) || !all(3)) { console.log("結果和教材不同"); process.exitCode = 1; }
