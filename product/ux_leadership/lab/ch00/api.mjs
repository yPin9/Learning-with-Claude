import { start } from "../app/server.mjs";
const srv = await start({ latency: 0 });
const post = async (b) => { const r = await fetch(srv.url + "/api/bookings", { method: "POST", body: JSON.stringify(b) }); console.log(r.status, JSON.stringify(await r.json())); };
await post({ room: "taipei", title: "測試", date: "2026-12-07", start: "10:00", end: "11:00" });
await post({ room: "taipei", title: "撞期", date: "2026-12-07", start: "10:30", end: "11:30" });
await post({ room: "taipei", title: "接著開", date: "2026-12-07", start: "11:00", end: "12:00" });
await post({ room: "taipei", title: "太長", date: "2026-12-08", start: "09:00", end: "14:00" });
await srv.close();
