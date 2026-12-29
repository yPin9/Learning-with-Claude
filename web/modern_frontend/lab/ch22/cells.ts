// toCells 的邊界：不在格線上的預約、兩筆碰到同一格。沒有一筆可以消失，24 格要剛好鋪滿。
import path from "node:path";
import { pathToFileURL } from "node:url";
import type { Booking } from "../shared/domain.ts";
import { compose } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";

const { dir, cleanup } = compose("app", ["ch22/app"]);
type Cell = { start: string; end: string; bookings: Booking[] };
const { toCells } = (await import(pathToFileURL(path.join(dir, "app/src/cells.ts")).href)) as { toCells: (b: Booking[]) => Cell[] };
const make = (title: string, start: string, end: string): Booking => ({ id: title.length, room: "seoul", title, date: "2026-12-02", start, end, owner: "azhe", bookedFor: null, version: 1 });
const CASES: Record<string, Booking[]> = {
  "整天空著": [],
  "一小時": [make("面談", "16:00", "17:00")],
  "緊接的兩筆": [make("面談", "16:00", "17:00"), make("覆盤", "17:00", "17:30")],
  "16:10 到 16:50": [make("面談", "16:10", "16:50")],
  "16:00–16:10 與 16:10–16:50": [make("面談", "16:00", "16:10"), make("覆盤", "16:10", "16:50")],
};
let whole = true, kept = true;
for (const [name, bookings] of Object.entries(CASES)) {
  const cells = toCells(bookings);
  whole &&= cells[0]?.start === "08:00" && cells.at(-1)?.end === "20:00" && cells.every((c, i) => i === 0 || cells[i - 1]!.end === c.start);
  kept &&= cells.flatMap((c) => c.bookings).length === bookings.length;
  console.log(`${name}：${cells.length} 格${cells.filter((c) => c.bookings.length).map((c) => `，${c.start}–${c.end}「${c.bookings.map((b) => b.title).join("、")}」`).join("")}`);
}
cleanup();
check("從 08:00 到 20:00 沒有縫、沒有重疊", whole);
check("沒有一筆預約消失", kept);
finish();
