// 代訂在資料模型裡長什麼樣子：怡君替淑芬訂，之後淑芬想看、想取消。
import { start } from "../app/server.mjs";
const { url, close } = await start({ latency: 0 });
const row = await (await fetch(url + "/api/bookings", { method: "POST", headers: { "content-type": "application/json" },
  body: JSON.stringify({ room: "tokyo", title: "客戶會議（淑芬）", date: "2026-12-08", start: "10:00", end: "11:00", owner: "yijun", attendees: "10" }) })).json();
console.log("存下來的預約：", JSON.stringify(row));
const mine = await (await fetch(url + "/api/bookings?owner=shufen")).json();
console.log("淑芬查自己的預約：", mine.length, "筆");
const del = await fetch(`${url}/api/bookings/${row.id}?user=shufen`, { method: "DELETE" });
console.log("淑芬取消這場會議：", del.status, JSON.stringify(await del.json()));
await close();
