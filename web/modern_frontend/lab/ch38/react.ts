// React 自己提供的量測：Profiler、Performance Tracks，各在哪一版 React 才有；再加上 INP 的歸因。
import { buildApp, type BuildOptions } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import type {} from "./watch/src/seen.ts"; // __seen 的型別
import { NOW, spots } from "./versions.ts";

type Mark = { name: string; ms: number; track: string; hints: string[] };
declare global { var __marks: Mark[] }
/** React 用 console.timeStamp 與 performance.measure 把資料交給開發者工具。攔下來就能印成文字。 */
const SPY = `globalThis.__marks = [];
const stamp = console.timeStamp.bind(console), measure = performance.measure.bind(performance);
console.timeStamp = (name, from, to, track, ...rest) => { if (track) __marks.push({ name, ms: to - from, track, hints: [] }); stamp(name, from, to, track, ...rest); };
performance.measure = (name, o) => { const d = o?.detail?.devtools; if (d?.track) __marks.push({ name, ms: o.end - o.start, track: d.track, hints: (d.properties ?? []).filter((p) => String(p[1]).includes("deeply equal")).map((p) => p[0].trim()) }); return measure(name, o); };`;
const profiling = { resolve: { alias: { "react-dom/client": "react-dom/profiling" } } };
const kinds: [string, BuildOptions][] = [["正式版", {}], ["profiling 版", { config: profiling }], ["開發版", { mode: "development" }]];
const got: Record<string, { commits: number; parts: number; phases: string[]; render: number; hints: string[] }> = {};

for (const [name, opts] of kinds) {
  const built = await buildApp({ overlays: [...NOW, "ch38/watch"], minify: false, ...opts });
  try {
    await stage({ built, init: SPY, server: { seed: "large", latency: 100 } }, async ({ page }) => {
      await page.locator(".block").first().waitFor();
      const go = await spots(page), cdp = await page.context().newCDPSession(page);
      await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
      await page.waitForTimeout(400); // 等開頁的工作都結束，INP 才不會算到前面
      await page.evaluate(() => { __marks = []; __seen.commits = []; __seen.inp = []; });
      await go.next();
      await page.waitForTimeout(700);
      const { marks, seen } = await page.evaluate(() => ({ marks: __marks, seen: __seen }));
      const parts = marks.filter((m) => m.track.startsWith("Components"));
      const phases = marks.filter((m) => m.track === "Blocking" && m.ms >= 0.5 && !m.name.endsWith("Track")).map((m) => `${m.name} ${Math.round(m.ms)}`);
      const hints = parts.flatMap((m) => m.hints.map((h) => `${m.name.replace(/\W/g, "")} 的 ${h}`));
      const render = seen.commits.reduce((n, c) => n + c.actual, 0);
      got[name] = { commits: seen.commits.length, parts: parts.length, phases, render, hints };
      console.log(`${name}：<Profiler> 回報 ${seen.commits.length} 次提交，元件軌道 ${parts.length} 筆${render ? `，渲染共約 ${Math.round(render)} ms` : ""}`);
      if (phases.length) console.log(`  ${phases.join(" → ")}`);
      if (hints.length) console.log(`  「內容相同但換了物件」${hints.length} 筆：${[...new Set(hints)].join("、")}`);
      const inp = seen.inp.at(-1);
      if (name === "正式版") {
        if (!inp) throw new Error("沒有收到 INP");
        console.log(`  INP ${Math.round(inp.value)} ms，目標 ${inp.target}：等待 ${Math.round(inp.delay)}、處理 ${Math.round(inp.handling)}、呈現 ${Math.round(inp.painting)}`);
      }
    });
  } finally { built.cleanup(); }
}
const [prod, slow, dev] = [got["正式版"]!, got["profiling 版"]!, got["開發版"]!];
check("正式版什麼都沒有回報", prod.commits === 0 && prod.parts === 0);
check("profiling 版和開發版都看到兩次提交", slow.commits === 2 && dev.commits === 2);
check("只有開發版會說「換了物件但內容相同」", dev.hints.length > 0 && slow.hints.length === 0);
check("開發版的渲染時間是 profiling 版的兩倍以上", dev.render > slow.render * 2);
finish();
