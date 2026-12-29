// 本章比較的幾種版本，以及把會議室放大十倍的假資料。
import type { Page } from "@playwright/test";
import type { Plugin } from "vite";
import { seedData } from "../server/data.ts";
import type { Options } from "../server/api.ts";
import type {} from "../app/src/probe.ts"; // __probe 的型別

export const BASE = ["ch15/app", "ch16/app", "ch17/app"];
export const SPLIT = [...BASE, "ch18/app"];
export const NOW = [...SPLIT, "ch21/app", "ch22/app"]; // 本章開始時的排程板
export const VERSIONS: Record<string, string[]> = {
  "前三章": BASE,
  "拆 context": SPLIT,
  "現況": NOW,
  "content-visibility": [...NOW, "ch38/app"],
  "虛擬清單": [...NOW, "ch38/window"],
};

/** 替 Row 補上計數。找不到位置就停下來，不要印出漂亮的 0。 */
export const countRows: Plugin = {
  name: "count-rows", enforce: "pre",
  transform(code, id) {
    if (!id.endsWith("/src/Row.tsx")) return;
    const spot = '  return (\n    <div className="row"';
    if (code.split(spot).length !== 2) throw new Error("Row.tsx 的寫法變了，計數放不進去");
    return code.replace(spot, () => `  if (globalThis.__probe) globalThis.__probe.Row = (globalThis.__probe.Row ?? 0) + 1;\n${spot}`);
  },
};

/** 600 間：把 60 間的種子資料複製十份。只給讀取用，寫入仍走原本的後端。 */
export function tenfold(): NonNullable<Options["handler"]> {
  const { rooms, bookings } = seedData("large"), copies = Array.from({ length: 10 }, (_, n) => n);
  const send = (body: unknown) => JSON.stringify(body);
  const all = send(copies.flatMap((n) => rooms.map((r, i) => ({ ...r, id: `${r.id}x${n}`, name: `Room ${String(n * 60 + i + 1).padStart(3, "0")}` }))));
  const byDate = new Map<string, string>();
  for (const date of new Set(bookings.map((b) => b.date))) byDate.set(date, send(copies.flatMap((n) => bookings.filter((b) => b.date === date).map((b) => ({ ...b, id: b.id * 10 + n, room: `${b.room}x${n}` })))));
  return (req, res) => {
    const url = new URL(req.url ?? "/", "http://localhost");
    const body = url.pathname === "/api/rooms" ? all : url.pathname === "/api/bookings" && req.method === "GET" ? byDate.get(url.searchParams.get("date") ?? "") : undefined;
    if (!body) return false;
    res.writeHead(200, { "content-type": "application/json" });
    res.end(body);
    return true;
  };
}

/** 先查好座標再錄影：錄影期間呼叫 getByRole，Playwright 會在頁面裡搜尋整棵樹，錄到的有三成是它。 */
export async function spots(page: Page): Promise<{ next: () => Promise<void>; prev: () => Promise<void>; pick: (n: number) => Promise<void> }> {
  const center = async (name: string) => { const b = await page.getByRole("button", { name, exact: true }).boundingBox(); if (!b) throw new Error(`找不到「${name}」`); return [b.x + b.width / 2, b.y + b.height / 2] as const; };
  const next = await center("後一天"), prev = await center("前一天");
  const free = await page.evaluate(() => [...document.querySelectorAll("#board .slot")].map((e) => e.getBoundingClientRect()).map((r) => [r.x + r.width / 2, r.y + r.height / 2] as const)
    .filter(([x, y]) => document.elementFromPoint(x, y)?.classList.contains("slot")).slice(0, 8));
  if (free.length < 8) throw new Error("畫面上的空格不夠");
  return { next: () => page.mouse.click(...next), prev: () => page.mouse.click(...prev), pick: (n) => page.mouse.click(...free[n % 8]!) };
}
