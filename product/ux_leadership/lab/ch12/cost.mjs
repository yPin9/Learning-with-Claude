// 多出來的 6 欄花掉什麼、換到什麼？時間用 KLM 估（Card、Moran、Newell 1980 的運算元），按鍵數是作者的假設。
import fs from "node:fs";
import { start } from "../app/server.mjs";

const K = 0.28, M = 1.35; // 秒：一般打字者按一鍵、動作前的心智準備
const EXTRA = [["人數", 1], ["部門代碼", 4], ["分機", 4], ["成本中心", 7], ["用途說明", 20], ["備註", 0]]; // 欄位、假設的按鍵數
let sum = 0;
for (const [name, keys] of EXTRA) {
  const s = (keys ? M : 0) + K * (keys + 1); // +1 是 Tab 到下一欄；備註選填，直接跳過
  sum += s;
  console.log(`  ${name.padEnd(5, "　")} ${String(keys).padStart(2)} 鍵  ${s.toFixed(1).padStart(4)} 秒`);
}
const opened = fs.readFileSync("data/events.csv", "utf8").split("\n").filter((l) => l.includes(",form_open,")).length;
console.log(`  合計 ${sum.toFixed(1)} 秒／次 × 四週 ${opened} 次 = ${(sum * opened / 3600).toFixed(1)} 小時`);

const srv = await start({ latency: 0 });
const junk = { attendees: "1", dept: "1", ext: "1", cost: "1", purpose: "1" };
const send = (b) => fetch(srv.url + "/api/bookings", { method: "POST", body: JSON.stringify(b) });
const base = { room: "seoul", title: "都填 1", date: "2026-12-09", start: "10:00", end: "11:00" };
console.log("多的欄位全填 1：", (await send({ ...base, ...junk })).status);
console.log("後端存下來的：", JSON.stringify((await (await fetch(srv.url + "/api/bookings?date=2026-12-09")).json())[0]));
await srv.close();
