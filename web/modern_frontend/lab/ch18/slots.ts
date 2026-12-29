// 同一塊板子、三個動作，八種寫法各讓幾個元件重跑。60 間會議室，1440 格。
import type { Plugin } from "vite";
import { check, finish } from "../tools/check.ts";
import { buildApp, kb } from "../tools/build.ts";
import { stage } from "../tools/stage.ts";
import { typecheck } from "../tools/typecheck.ts";
import type {} from "../app/src/probe.ts"; // __probe 的型別
import { VERSIONS } from "./versions.ts";

process.setMaxListeners(40); // 每次打包都登記一個清理函式，八個版本會超過預設的 10 個
/** v1 沒有替 Row 計數，打包時補一行。找不到位置就停下來，不要印出漂亮的 0。 */
const countRows: Plugin = {
  name: "count-rows", enforce: "pre",
  transform(code, id) {
    if (!id.endsWith("/src/Row.tsx")) return;
    const spot = '  return (\n    <div className="row" data-room';
    if (code.split(spot).length !== 2) throw new Error("Row.tsx 的寫法變了，計數放不進去");
    return code.replace(spot, () => `  if (globalThis.__probe) globalThis.__probe.Row = (globalThis.__probe.Row ?? 0) + 1;\n${spot}`);
  },
};
type Counts = [board: number, row: number, slot: number];
type Result = { type: Counts; pick: Counts; other: Counts; typeMs: number; pickMs: number; size: number };
const rows: Record<string, Result> = {};
const show = (c: Counts) => c.join("／");

console.log("每欄是 Board／Row／Slot 執行的次數");
for (const [name, overlays] of Object.entries(VERSIONS)) {
  const types = typecheck(overlays);
  if (!types.ok) throw new Error(`${name} 型別檢查失敗\n${types.output}`);
  const built = await buildApp({ overlays, plugins: [countRows] });
  try {
    await stage({ built, init: "globalThis.__probe = {}", server: { seed: "large" } }, async ({ page, server, errors }) => {
      const slot = (room: string, start: string) => page.locator(`[data-room="${room}"] [data-start="${start}"]`);
      await page.locator(".block").first().waitFor();
      await slot("r1", "08:00").dispatchEvent("click"); // 先選一格，之後量「換選」
      await page.waitForTimeout(200);
      const during = async (action: () => Promise<unknown>): Promise<Counts> => {
        await page.evaluate(() => { globalThis.__probe = {}; });
        await action();
        await page.waitForTimeout(150);
        return page.evaluate(() => { const p = globalThis.__probe!; return [p.Board ?? 0, p.Row ?? 0, p.Slot ?? 0] as [number, number, number]; });
      };
      const type = await during(() => page.locator("#query").pressSequentially("r")); // 60 間都含 r，畫面不變
      const pick = await during(() => slot("r2", "09:00").dispatchEvent("click"));
      if (!(await slot("r2", "09:00").getAttribute("class"))?.includes("on")) throw new Error("沒有真的選到");
      const other = await during(async () => {
        const res = await page.request.delete(`${server.url}/api/bookings/1`, { headers: { "x-user": "azhe" } });
        if (!res.ok()) throw new Error(`取消失敗 ${res.status()}`);
      });
      // 從動作到 React 改完 DOM 的時間，不含樣式與繪製。CPU 放慢四倍，各做 11 次取最快的，減少其他程式的干擾。
      const cdp = await page.context().newCDPSession(page);
      await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
      const [typeMs, pickMs] = await page.evaluate(async () => {
        const best = async (act: (i: number) => void) => {
          const took: number[] = [];
          for (let i = 0; i < 11; i++) {
            const t = performance.now();
            act(i);
            await new Promise<void>((done) => queueMicrotask(() => queueMicrotask(done))); // React 用微任務渲染，排在它後面
            took.push(performance.now() - t);
            await new Promise((r) => setTimeout(r, 20));
          }
          return Math.min(...took);
        };
        const cells = [...document.querySelectorAll<HTMLElement>('[data-room="r3"] .slot')];
        const picked = await best((i) => cells[i]!.click());
        if (!cells[10]!.classList.contains("on")) throw new Error("沒有選到，時間不算數");
        document.querySelector<HTMLInputElement>("#query")!.focus();
        const typed = await best((i) => document.execCommand(i % 2 ? "insertText" : "delete", false, "r"));
        return [typed, picked] as const;
      });
      if (errors.length) throw new Error(errors.join("\n"));
      const size = built.assets.filter((a) => a.name.endsWith(".js")).reduce((n, a) => n + a.gzip, 0);
      rows[name] = { type, pick, other, typeMs, pickMs, size };
      console.log(`${name}：打一個字 ${show(type)}，換選一格 ${show(pick)}，別人取消一筆 ${show(other)}`);
    });
  } finally { built.cleanup(); }
}
console.log("-- CPU 放慢四倍，從動作到 DOM 改完（v1 打字分兩輪，這個量法只看得到第一輪，不列）");
for (const [name, r] of Object.entries(rows)) if (name !== "v1") console.log(`${name}：打字約 ${Math.round(r.typeMs)} ms，換選約 ${Math.round(r.pickMs)} ms；gzip ${kb(r.size)}`);
const is = (name: string, type: string, pick: string) => show(rows[name]!.type) === type && show(rows[name]!.pick) === pick;
check("只加 memo，一次也沒省到", is("只加 memo", "1／60／1440", "1／60／1440"));
check("value 每次重建，每一列照跑", is("拆了 context，value 每次重建", "1／60／0", "1／60／2"));
check("每格自己讀選取，換選時全部重跑", rows["拆了，每格自己讀選取"]!.pick[2] === 1440);
check("ch18/app 打字不碰格子，換選只動兩格", is("ch18/app", "1／0／0", "1／2／2"));
check("store 版換選時連 Board 都不跑，換成 Zustand 次數相同", is("自寫 store", "1／0／0", "0／0／2") && is("Zustand", "1／0／0", "0／0／2"));
finish();
