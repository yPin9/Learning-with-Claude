// 編譯器的帳：渲染時間（profiling 版 React 自己量的）、記憶體、打包時間。時間會飄，看範圍。
import { buildApp, type Built } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import type {} from "../ch38/watch/src/seen.ts"; // __seen 的型別
import { median } from "../ch38/breakdown.ts";
import { compiler } from "./compiler.ts";

const NOW = ["ch15/app", "ch16/app", "ch17/app", "ch18/app", "ch21/app", "ch22/app"];
const config = { resolve: { alias: { "react-dom/client": "react-dom/profiling" } } };
const range = (xs: number[], digits = 0) => `${median(xs).toFixed(digits)}（${Math.min(...xs).toFixed(digits)}–${Math.max(...xs).toFixed(digits)}）`;
process.setMaxListeners(60);

console.log("換一天的渲染時間，毫秒，CPU 放慢四倍，8 次的中位數（最小–最大）");
const heap: Record<string, number> = {};
for (const [name, overlays] of [["現況", NOW], ["現況，Block 不讀 context", [...NOW, "ch39/mine"]]] as const) {
  const built: Built[] = [];
  for (const on of [false, true]) built.push(await buildApp({ overlays: [...overlays, "ch38/watch"], config, plugins: [on ? compiler() : []] }));
  const took: number[][] = [[], []];
  for (const i of [0, 1, 1, 0]) await stage({ built: built[i]!, server: { seed: "large" } }, async ({ page }) => { // 前後各量一次，機器變忙時兩邊都吃到
    await page.locator(".block").first().waitFor();
    const cdp = await page.context().newCDPSession(page);
    await cdp.send("Performance.enable");
    await cdp.send("HeapProfiler.collectGarbage");
    heap[`${name}${i}`] = (await cdp.send("Performance.getMetrics")).metrics.find((m) => m.name === "JSHeapUsedSize")!.value / 1e6;
    await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
    for (let n = 0; n < 5; n++) {
      await page.evaluate(() => { __seen.commits = []; });
      await page.getByRole("button", { name: n % 2 ? "前一天" : "後一天" }).click();
      await page.waitForTimeout(250);
      const all = await page.evaluate(() => __seen.commits.map((c) => c.actual));
      if (all.length !== 2) throw new Error(`預期 2 次提交，收到 ${all.length}`);
      if (n) took[i]!.push(all[0]! + all[1]!);
    }
  });
  console.log(`  ${name}：不用 ${range(took[0]!)}，用 ${range(took[1]!)}；堆積 ${heap[`${name}0`]!.toFixed(1)} → ${heap[`${name}1`]!.toFixed(1)} MB`);
  for (const b of built) b.cleanup();
}
const ms: number[][] = [[], []];
for (let n = 0; n < 5; n++) for (const i of n % 2 ? [1, 0] : [0, 1]) { const b = await buildApp({ overlays: NOW, plugins: [i ? compiler() : []] }); if (n) ms[i]!.push(b.ms); b.cleanup(); }
console.log(`打包時間，毫秒，4 次：不用 ${range(ms[0]!)}，用 ${range(ms[1]!)}`);
check("用編譯器打包比較久（最快的一次互相比）", Math.min(...ms[1]!) > Math.min(...ms[0]!));
finish();
