// 用起來是什麼樣子：失敗用 code 分開處理，漏掉一種就編不過。
import { assertNever } from "../ch07/state.ts";
import { start } from "../server/api.ts";
import { createClient, type Failure } from "./solution/client.ts";

function explain(e: Failure): string {
  switch (e.code) {
    case "E-4090": return `這個時段和 ${e.conflict.start}–${e.conflict.end} 重疊，換一個時間`;
    case "E-4012": return `「${e.field}」這一欄要修改（規則 ${e.rule}）`;
    case "E-4120": return `有人先改過了，現在是 ${e.current.start}–${e.current.end}`;
    case "E-4030": return "只有預約的人可以修改";
    case "E-4040": return "這筆預約已經不在了";
    case "E-4000": return "送出的格式有問題，請回報";
    case "NETWORK": return "連不上，請檢查網路後再試";
    case "BAD_RESPONSE": return `伺服器的回應看不懂（${e.status}）：${e.where[0]}`;
    default: return assertNever(e);
  }
}
const server = await start({ seed: "dirty" });
try {
  const client = createClient({ baseUrl: server.url });
  const draft = { room: "taipei", title: "面談", date: "2026-12-03", start: "10:30", end: "11:30" };
  const clash = await client("POST /api/bookings", { body: draft });
  console.log(clash.ok ? `訂到了 ${clash.data.id}` : explain(clash.error));
  const late = await client("POST /api/bookings", { body: { ...draft, start: "11:00", end: "12:00" } });
  console.log(late.ok ? `訂到了 ${late.data.id}，版本 ${late.data.version}` : explain(late.error));
  const day = await client("GET /api/bookings", { query: { date: "2026-12-03" } });
  console.log(day.ok ? `${day.data.length} 筆` : explain(day.error));
} finally { await server.close(); }
