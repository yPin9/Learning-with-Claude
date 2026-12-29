// 換日期時，時間花在哪些函式？用取樣剖析器：每 0.1 毫秒問一次「現在執行到哪裡」，數每個函式被問到幾次。
import type { Plugin } from "vite";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { NOW, spots } from "./versions.ts";

const TIMES = 8;
type Report = { ms: number; owner: Map<string, number>; ours: [string, number][]; calls: Record<string, number> };
/** React 和我們的程式分成兩個檔案，剖析結果才分得出是誰的。不壓縮，函式才有名字。 */
const config = { build: { rolldownOptions: { output: { codeSplitting: { groups: [{ name: "react", test: /node_modules[\\/](react|react-dom|scheduler)[\\/]/ }] } } } } };

/** 順便數兩個函式被呼叫幾次。 */
const countCalls: Plugin = {
  name: "count-calls", enforce: "pre",
  transform(code, id) {
    for (const [file, spot, name] of [["/src/format.ts", "export function formatDate(date: string): string {", "formatDate"], ["/shared/domain.ts", "export const toMinutes = (t: string): number => {", "toMinutes"]] as const) {
      if (!id.endsWith(file)) continue;
      if (!code.includes(spot)) { if (name === "formatDate") return; throw new Error(`${file} 的寫法變了，數不到`); } // ch24 換掉了 formatDate，那一版不數
      return code.replace(spot, `${spot} globalThis.__probe.${name} = (globalThis.__probe.${name} ?? 0) + 1;`);
    }
  },
};

/** 準備一個日期格式器要多久，看機器忙不忙；準備了幾次，每次都一樣。錄完才裝上這個計數器，免得它被錄進去。 */
const countFormatters = () => {
  const more = () => { globalThis.__probe!.formatter = (globalThis.__probe!.formatter ?? 0) + 1; };
  const old = Date.prototype.toLocaleDateString; // 每呼叫一次，就準備一個格式器
  Date.prototype.toLocaleDateString = function (...a: Parameters<typeof old>) { more(); return old.apply(this, a); };
  Intl.DateTimeFormat = new Proxy(Intl.DateTimeFormat, { construct(t, a) { more(); return new t(...a); }, apply(t, _, a) { more(); return t(...a); } });
};

async function profile(overlays: string[], byRole = false): Promise<Report> {
  const built = await buildApp({ overlays, minify: false, config, plugins: [countCalls] });
  try {
    return await stage({ built, init: "globalThis.__probe = {}", server: { seed: "large" } }, async ({ page }) => {
      await page.locator(".block").first().waitFor();
      const go = await spots(page), cdp = await page.context().newCDPSession(page);
      await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
      await cdp.send("Profiler.enable");
      await cdp.send("Profiler.setSamplingInterval", { interval: 100 });
      await page.evaluate(() => { globalThis.__probe = {}; });
      await cdp.send("Profiler.start");
      for (let i = 0; i < TIMES; i++) {
        if (byRole) await page.getByRole("button", { name: i % 2 ? "前一天" : "後一天" }).click();
        else await (i % 2 ? go.prev() : go.next());
        await new Promise((r) => setTimeout(r, 200));
      }
      const { profile: p } = await cdp.send("Profiler.stop");
      const calls = await page.evaluate(() => ({ ...globalThis.__probe }));
      await page.evaluate(countFormatters);
      for (const move of [go.next, go.prev]) { await move(); await new Promise((r) => setTimeout(r, 200)); }
      calls.formatter = await page.evaluate(() => (globalThis.__probe!.formatter ?? 0) / 2);
      const took = new Map<number, number>(), owner = new Map<string, number>(), ours = new Map<string, number>();
      p.samples!.forEach((id, i) => took.set(id, (took.get(id) ?? 0) + p.timeDeltas![i]! / 1000 / TIMES));
      const nodes = new Map(p.nodes.map((n) => [n.id, n])), parent = new Map(p.nodes.flatMap((n) => (n.children ?? []).map((c) => [c, n.id] as const)));
      const whose = (url: string) => (url.includes("/assets/react") ? "React" : url.includes("/assets/") ? "我們的程式" : url ? "別人" : "");
      const add = (m: Map<string, number>, k: string, v: number) => m.set(k, (m.get(k) ?? 0) + v);
      for (const n of p.nodes) {
        const ms = took.get(n.id) ?? 0, name = n.callFrame.functionName;
        if (!ms || /^\((idle|program|root)\)$/.test(name)) continue;
        if (name === "(garbage collector)") { add(owner, "回收記憶體", ms); continue; }
        if (n.callFrame.scriptId === "0") { // 瀏覽器內建的函式，沒有原始碼
          let up = parent.get(n.id);
          while (up && !whose(nodes.get(up)!.callFrame.url)) up = parent.get(up);
          const by = up ? whose(nodes.get(up)!.callFrame.url) : "";
          if (by === "我們的程式") { add(owner, by, ms); add(ours, nodes.get(up!)!.callFrame.functionName || "（沒有名字）", ms); }
          else add(owner, by === "React" ? "React 呼叫的 DOM 函式" : "其他", ms);
          continue;
        }
        const by = whose(n.callFrame.url) || "測試工具";
        add(owner, by, ms);
        if (by === "我們的程式") add(ours, name || "（沒有名字）", ms);
      }
      return { ms: [...owner.values()].reduce((a, b) => a + b, 0), owner, ours: [...ours].sort((a, b) => b[1] - a[1]), calls };
    });
  } finally { built.cleanup(); }
}
const pct = (r: Report, v: number) => `${Math.round((v / r.ms) * 100)}%`;
const line = (r: Report) => [...r.owner].sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k} ${pct(r, v)}`).join("、");
const top = (r: Report) => r.ours.slice(0, 5).map(([k, v]) => `${k} ${v.toFixed(1)} ms（${pct(r, v)}）`).join("、");

const dirty = await profile(NOW, true), clean = await profile(NOW), fixed = await profile([...NOW, "ch24/app"]);
for (const [n, r] of [["用 getByRole 點", dirty], ["用座標點", clean], ["用座標點，疊上 ch24/app", fixed]] as const) console.log(`${n}：每次約 ${Math.round(r.ms)} ms\n  ${line(r)}\n  ${top(r)}`);
const each = (name: string) => Math.round((clean.calls[name] ?? 0) / TIMES);
console.log(`每換一天，formatDate 執行 ${each("formatDate")} 次，toMinutes 執行 ${each("toMinutes")} 次`);
console.log(`準備日期格式器：現況每換一天 ${clean.calls.formatter} 次，疊上 ch24/app ${fixed.calls.formatter} 次`);
check("getByRole 會被錄進去，座標點擊不會", (dirty.owner.get("測試工具") ?? 0) > dirty.ms * 0.05 && (clean.owner.get("測試工具") ?? 0) < clean.ms * 0.02);
check("formatDate 每次都準備一個格式器，換掉之後一次都不用", each("formatDate") > 0 && clean.calls.formatter === each("formatDate") && fixed.calls.formatter === 0);
finish();
