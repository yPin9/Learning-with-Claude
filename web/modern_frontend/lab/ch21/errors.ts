// 讓後端真的拒絕 11 次，看每一次對到哪一欄、哪一句話。不開瀏覽器。
import path from "node:path";
import { pathToFileURL } from "node:url";
import type { ApiError, BookingDraft } from "../shared/domain.ts";
import { start } from "../server/api.ts";
import { compose } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";

const { dir, cleanup } = compose("app", ["ch21/app"]); // errors.ts 的相對路徑要在組好的 app 裡才對得上
const { explain } = (await import(pathToFileURL(path.join(dir, "app/src/errors.ts")).href)) as { explain: (error: ApiError, sent: BookingDraft) => { field: string | null; text: string } };
const server = await start();
const good = { room: "seoul", title: "面談", date: "2026-12-02", start: "16:00", end: "17:00" };
const CASES: [string, Partial<BookingDraft> | string][] = [
  ["沒選會議室", { room: "" }], ["主旨全是空白", { title: "  " }], ["日期壞掉", { date: "12/2" }],
  ["沒填開始", { start: "" }], ["沒填結束", { end: "" }], ["10:00，已經過了", { start: "10:00", end: "11:00" }],
  ["16:00 到 15:30", { end: "15:30" }], ["19:30 到 20:30", { start: "19:30", end: "20:30" }], ["五小時", { start: "14:30", end: "19:30" }],
  ["和專案週報重疊", { room: "tokyo", start: "15:30", end: "16:30" }], ["不是 JSON", "{"],
];
const fields: (string | null)[] = [], texts = new Set<string>();
try {
  for (const [label, change] of CASES) {
    const sent: BookingDraft = typeof change === "string" ? good : { ...good, ...change };
    const res = await fetch(`${server.url}/api/bookings`, { method: "POST", headers: { "content-type": "application/json" }, body: typeof change === "string" ? change : JSON.stringify(sent) });
    if (res.ok) throw new Error(`「${label}」應該被拒絕，卻訂成了`);
    const body = (await res.json()) as ApiError; // 本機的假後端，格式固定
    const { field, text } = explain(body, sent);
    fields.push(field); texts.add(text);
    console.log(`${label}｜${body.code} ${body.field ?? "—"} ${body.rule ?? "—"}｜${field ?? "整張表單"}｜${text}`);
  }
} finally { await server.close(); cleanup(); }
check("11 種拒絕，11 句不同的話", texts.size === 11, `${texts.size} 句`);
check("只有使用者改不了的兩種沒有對到欄位", fields.filter((f) => f === null).length === 2);
check("19:30 到 20:30，後端說 start，畫面指向 end", fields[7] === "end");
finish();
