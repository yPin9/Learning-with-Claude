// 三個真正的問題、兩個版本、八筆回報。不同的分組方法會分成幾組？
import { stampHtml } from "../ch34/plugins.ts";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import type { Event } from "./app/src/monitor.ts";
import { events, fingerprint, locate, takeMaps, until, type Place } from "./receive.ts";

type Row = { bug: string; version: string; event: Event; places: Place[] };
const rows: Row[] = [];
for (const [version, overlays] of [["1.0", ["ch42/app"]], ["1.1", ["ch42/app", "ch42/next"]]] as const) {
  const built = await buildApp({ root: "ch42/page", overlays: [...overlays], plugins: [stampHtml(version)], config: { build: { sourcemap: "hidden" } } }), maps = takeMaps(built.dir);
  try {
    await stage({ built, open: null }, async ({ page, server, url }) => {
      for (const [name, arg] of [["openBooking"], ["openRoom"], ["find", "1003"], ["find", "20417"]]) {
        const before = server.reports.length;
        await page.goto(url); await page.waitForFunction("globalThis.run");
        await page.evaluate(([n, a]) => (globalThis as unknown as { run(n: string, a?: string): void }).run(n!, a), [name, arg]);
        await until(() => server.reports.length > before);
        const event = events(server.reports.slice(before))[0]!;
        rows.push({ bug: name!, version, event, places: locate(event.frames, maps) });
      }
    });
  } finally { built.cleanup(); }
}
console.log("版本｜訊息｜壓縮後的位置｜還原後的位置");
for (const r of rows) console.log(`${r.version}｜${r.event.message}｜${r.event.frames[0]!.file.replace("/assets/", "")}:${r.event.frames[0]!.line}:${r.event.frames[0]!.col}｜${r.places[0]!.file}:${r.places[0]!.line}`);
const ways: [string, (r: Row) => string][] = [
  ["訊息", (r) => r.event.message],
  ["壓縮後的堆疊", (r) => JSON.stringify(r.event.frames)],
  ["還原後第一格的檔案與行號", (r) => `${r.places[0]!.file}:${r.places[0]!.line}`],
  ["還原後的檔案與那一行的內容", (r) => fingerprint(r.event, r.places)],
];
console.log("用什麼分組｜分成幾組（實際是 3 個問題）｜把不同問題混在一起");
let last = 0;
for (const [name, key] of ways) {
  const groups = Map.groupBy(rows, key), mixed = [...groups.values()].some((g) => new Set(g.map((r) => r.bug)).size > 1);
  last = mixed ? -1 : groups.size;
  console.log(`${name}｜${groups.size}｜${mixed ? "會" : "不會"}`);
}
check("跨兩個版本仍是三組", last === 3 && rows.length === 8);
finish();
