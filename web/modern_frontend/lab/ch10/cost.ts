// 檢查要花多少時間？拿 JSON.parse 當尺，兩者都是逐一走過每個值。
import * as z from "zod";
import { seedData } from "../server/data.ts";
import type { Booking } from "../shared/domain.ts";
import * as guard from "./by-guard.ts";
import * as mini from "./by-mini.ts";
import * as zod from "./by-zod.ts";

const day = seedData("large").bookings.filter((b) => b.date === "2026-12-02");
const many = Array.from({ length: 10_000 }, (_, i): Booking => ({ ...day[i % day.length]!, id: i }));
const compiled = z.compile(zod.schema);

function median(run: () => number, expected: number): number {
  const times: number[] = [];
  for (let i = 0; i < 31; i++) {
    const t = performance.now(), n = run();
    times.push(performance.now() - t);
    if (n !== expected) throw new Error(`只通過 ${n} 筆，應該是 ${expected}`);
  }
  return times.sort((a, b) => a - b)[15]!;
}
for (const rows of [day, many]) {
  const text = JSON.stringify(rows), data: unknown[] = JSON.parse(text);
  const count = (parse: (v: unknown) => unknown) => () => data.filter((v) => parse(v) !== null).length;
  const ways: [string, () => number][] = [
    ["JSON.parse", () => (JSON.parse(text) as unknown[]).length],
    ["手寫", count(guard.parse)], ["迷你庫", count(mini.parse)], ["zod", count(zod.parse)],
    ["zod（z.compile）", count((v) => (compiled.safeParse(v).success ? v : null))],
  ];
  console.log(`${rows.length} 筆，${(text.length / 1000).toFixed(0)} kB 的 JSON`);
  for (const [name, run] of ways) console.log(`  ${median(run, rows.length).toFixed(2).padStart(6)} ms  ${name}`);
}
