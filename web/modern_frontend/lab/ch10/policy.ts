// 三筆資料壞了一筆：整批退回、丟掉壞的、修補，畫面各會顯示什麼？再看後端怎麼對待同一筆。
import { start } from "../server/api.ts";
import type { Booking } from "../shared/domain.ts";
import { array, type Schema } from "./app/src/schema.ts";
import { schema } from "./by-mini.ts";

const POLICIES: Record<string, (rows: unknown[]) => Booking[] | null> = {
  整批退回: (rows) => { const r = array(schema)(rows); return r.ok ? r.data : null; },
  丟掉壞的: (rows) => rows.flatMap((row) => { const r = schema(row); return r.ok ? [r.data] : []; }),
  修補: (rows) => { const r = array(repaired)(rows); return r.ok ? r.data : null; },
};
// 猜測：開始時間不明就當成從開門算起。寧可多擋，不要讓人撞上。
const repaired: Schema<Booking> = (v, path) => schema(typeof v === "object" && v !== null && "start" in v && v.start === null ? { ...v, start: "08:00" } : v, path);

const server = await start({ seed: "dirty" });
const log = console.error;
console.error = () => {}; // 假後端會把例外印到終端機，這裡只看它回什麼
try {
  const rows: unknown = await (await fetch(`${server.url}/api/bookings?date=2026-12-03`)).json();
  if (!Array.isArray(rows) || rows.length !== 3) throw new Error("種子資料變了，實驗前提不成立");
  for (const [name, apply] of Object.entries(POLICIES)) {
    const shown = apply(rows);
    if (!shown) { console.log(`${name}：一筆都不顯示，畫面要說「載入失敗」`); continue; }
    const seoul = shown.find((b) => b.room === "seoul");
    console.log(`${name}：顯示 ${shown.length} 筆；Seoul 看起來${seoul ? ` ${seoul.start}–${seoul.end} 有人` : "整天空著"}`);
  }
  for (const [from, to] of [["11:00", "11:30"], ["13:00", "13:30"]]) {
    const res = await fetch(`${server.url}/api/bookings`, { method: "POST", body: JSON.stringify({ room: "seoul", title: "面談", date: "2026-12-03", start: from, end: to }) });
    const body = await res.json() as { code?: string }; // 只拿來印，不往下傳
    console.log(`訂 Seoul ${from}–${to}：${res.status} ${body.code ?? "訂到了"}`);
  }
} finally { console.error = log; await server.close(); }
