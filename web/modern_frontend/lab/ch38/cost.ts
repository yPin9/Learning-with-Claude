// 換一天、換選一格，各種版本要做多少事。次數可以重現；毫秒是多次的中位數，會飄；60 間放慢四倍，600 間不放慢。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { trace, type Span } from "../tools/trace.ts";
import { breakdown, KINDS, median, total, type Cost } from "./breakdown.ts";
import { countRows, spots, tenfold, VERSIONS } from "./versions.ts";

type Work = { row: number; styled: number; laid: number; cost: Cost[] };
type Result = { elements: number; day: Work; pick?: Work };
const ROUNDS = 3; // 要更穩就調大，600 間那幾項會很久
const styled = (spans: Span[]) => spans.filter((s) => s.name === "UpdateLayoutTree").reduce((n, s) => n + Number(s.args?.elementCount ?? 0), 0);
const laid = (spans: Span[]) => spans.filter((s) => s.name === "Layout").reduce((n, s) => n + ((s.args?.beginData as { dirtyObjects?: number } | undefined)?.dirtyObjects ?? 0), 0);

async function measure(overlays: string[], many: boolean): Promise<Result> {
  const built = await buildApp({ overlays, plugins: [countRows] });
  try {
    return await stage({ built, init: "globalThis.__probe = {}", server: many ? { handler: tenfold() } : { seed: "large" } }, async ({ page, errors }) => {
      await page.locator(".block").first().waitFor();
      const go = await spots(page), cdp = await page.context().newCDPSession(page);
      const elements = await page.evaluate(() => document.querySelectorAll("*").length);
      await cdp.send("Emulation.setCPUThrottlingRate", { rate: many ? 1 : 4 });
      const settle = () => page.evaluate(() => new Promise<void>((done) => requestAnimationFrame(() => setTimeout(done, 30))));
      const run = async (act: (i: number) => Promise<unknown>): Promise<Work> => {
        const cost: Cost[] = [];
        let spans: Span[] = [], row = 0;
        for (let i = 0; i <= ROUNDS; i++) { // 第 0 次暖身，不採計
          await page.evaluate(() => { globalThis.__probe = {}; });
          spans = await trace(page, async () => { await act(i); await settle(); });
          row = await page.evaluate(() => globalThis.__probe!.Row ?? 0);
          if (i) cost.push(breakdown(spans));
        }
        return { row, styled: styled(spans), laid: laid(spans), cost };
      };
      const day = await run(async (i) => {
        const back = page.waitForResponse((r) => r.url().includes("/api/bookings"));
        await (i % 2 ? go.prev() : go.next());
        await back;
        await settle();
      });
      if (many && !errors.length) return { elements, day };
      const pick = await run((i) => go.pick(i));
      if (errors.length) throw new Error(errors.join("\n"));
      return { elements, day, pick };
    });
  } finally { built.cleanup(); }
}
const count = (w: Work) => `Row ${w.row}、樣式 ${w.styled}、版面 ${w.laid}`;
const time = (w: Work) => {
  const all = w.cost.map(total).sort((a, b) => a - b);
  return `${KINDS.map((k) => `${k} ${Math.round(median(w.cost.map((c) => c[k])))}`).join("、")}；合計 ${Math.round(median(all))}（${Math.round(all[0]!)}–${Math.round(all.at(-1)!)}）`;
};
const plan: [number, string][] = [
  [60, "前三章"], [60, "拆 context"], [60, "現況"], [60, "content-visibility"], [60, "虛擬清單"], [60, "現況"], // 現況量兩次，差多少就是這台機器的雜訊
  [600, "現況"], [600, "content-visibility"], [600, "虛擬清單"],
];
const got: Record<string, Result> = {};
for (const [size, name] of plan) {
  const key = got[`${size} ${name}`] ? `${size} ${name}（再量一次）` : `${size} ${name}`;
  const r = (got[key] = await measure(VERSIONS[name]!, size === 600));
  console.log(`${key.replace(" ", " 間｜")}：元素 ${r.elements}\n  換一天 ${count(r.day)}${r.pick ? `；選一格 ${count(r.pick)}` : ""}`);
}
console.log(`-- 毫秒，${ROUNDS} 次的中位數（最小–最大）。60 間放慢四倍，600 間不放慢`);
for (const [key, r] of Object.entries(got)) {
  console.log(`${key.replace(" ", " 間｜")}\n  換一天 ${time(r.day)}`);
  if (r.pick) console.log(`  選一格 ${time(r.pick)}`);
}
const day = (k: string) => got[k]!.day, pick = (k: string) => got[k]!.pick!;
check("拆 context 只省到選一格，換一天照舊", pick("60 前三章").row === 60 && pick("60 拆 context").row <= 2 && day("60 前三章").row === day("60 拆 context").row);
check("虛擬清單讓換一天要跑的列少一半以上", day("60 虛擬清單").row * 2 < day("60 現況").row && day("600 虛擬清單").row < 60);
check("content-visibility 沒有少跑任何一列，少的是樣式與版面", day("600 content-visibility").row === day("600 現況").row && day("600 content-visibility").laid < day("600 現況").laid * 0.7);
check("600 間時，虛擬清單比現況少花一半以上的時間", median(day("600 虛擬清單").cost.map(total)) * 2 < median(day("600 現況").cost.map(total)));
finish();
