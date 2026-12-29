// 自動檢查看得到什麼。先比三個版本，再把 grid 版弄壞四處，看誰發現。
import fs from "node:fs";
import path from "node:path";
import type { Plugin } from "vite";
import { LAB } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { BEFORE, BUTTONS, GRID } from "./versions.ts";

const AXE = fs.readFileSync(path.join(LAB, "node_modules/axe-core/axe.min.js"), "utf8");
type Found = { axe: string[]; ran: number; keys: boolean; kept: boolean; named: boolean };
/** 換掉一段原始碼。找不到就停：沒弄壞卻說「沒有人發現」是最糟的結果。 */
function breakIt(file: string, from: string | RegExp, to: string): Plugin {
  let hit = false;
  return {
    name: "break-it", enforce: "pre",
    transform(code, id) { if (id.endsWith(`/src/${file}`) && (typeof from === "string" ? code.includes(from) : from.test(code))) { hit = true; return code.replace(from, to); } return undefined; },
    buildEnd() { if (!hit) throw new Error(`${file} 裡找不到要弄壞的地方`); },
  };
}
async function look(overlays: string[], plugins: Plugin[] = []): Promise<Found> {
  return stage({ overlays, plugins }, async ({ page, server }) => {
    await page.locator(".block").first().waitFor();
    await page.evaluate(AXE);
    const { ids, ran } = await page.evaluate(async () => {
      const r = await (globalThis as unknown as { axe: { run: () => Promise<{ violations: { id: string; nodes: unknown[] }[]; passes: unknown[] }> } }).axe.run(); // 剛剛才注入
      return { ids: r.violations.map((v) => `${v.id}×${v.nodes.length}`), ran: r.passes.length };
    });
    if (!ran) throw new Error("axe 一條規則都沒有跑到");
    const cell = page.locator('[data-room="seoul"] [data-start="16:00"]');
    await cell.focus({ timeout: 1000 }).catch(() => {});
    await page.keyboard.press("ArrowRight");
    const keys = (await page.evaluate(() => (document.activeElement as HTMLElement).dataset.start)) === "16:30";
    const named = /seoul 16:00/i.test(await cell.ariaSnapshot());
    await cell.focus({ timeout: 1000 }).catch(() => {});
    await page.request.post(`${server.url}/api/bookings`, { headers: { "x-user": "zhiming" }, data: { room: "seoul", title: "面試", date: "2026-12-02", start: "15:30", end: "17:00" } });
    await page.locator('[data-room="seoul"] .block').waitFor();
    const kept = await page.evaluate(() => !!document.activeElement?.closest("#board"));
    return { axe: ids, ran, keys, kept, named };
  });
}
console.log("-- axe-core 4.14.1，整頁");
const versions: Record<string, Found> = {};
for (const [name, overlays] of [["可以點的 div", BEFORE], ["每格一個 button", BUTTONS], ["grid", GRID]] as const) {
  const f = (versions[name] = await look(overlays));
  console.log(`${name}：違規 ${f.axe.length} 條${f.axe.length ? `（${f.axe.join("、")}）` : ""}，通過 ${f.ran} 條`);
}
console.log("-- 弄壞 grid 版\n弄壞的地方｜axe｜按方向鍵｜看名稱｜焦點還在嗎");
const BREAKS: [string, Plugin][] = [
  ["拿掉方向鍵的處理", breakIt("Board.tsx", "onKeyDown={pressed} ", "")],
  ["空格子沒有名稱", breakIt("Slot.tsx", / aria-label=\{`[^`]*`\}/, "")],
  ["不補回焦點", breakIt("Board.tsx", "if (inside.current && document.activeElement === document.body) focusActive();", "")],
  ["列少了 role=\"row\"", breakIt("Row.tsx", ' role="row"', "")],
];
const matrix: string[] = [];
for (const [name, plugin] of BREAKS) {
  const f = await look(GRID, [plugin]);
  const cells = [f.axe.length > 0, !f.keys, !f.named, !f.kept].map((caught) => (caught ? "抓到" : "—"));
  matrix.push(cells.join(""));
  console.log(`${name}｜${cells.join("｜")}${f.axe.length ? `（${f.axe.map((x) => x.split("×")[0]).join("、")}）` : ""}`);
}
const g = versions.grid!;
check("grid 版四種檢查都過", !g.axe.length && g.keys && g.named && g.kept);
check("四處弄壞都有人發現", matrix.length === 4 && matrix.every((m) => m.includes("抓到")));
finish();
