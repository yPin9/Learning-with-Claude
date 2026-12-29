// 用現有的 API 能不能在送出前算出替代時段？順便數請求次數，並看資料多給了什麼。
import { start, NOW } from "../app/server.mjs";
import { check } from "./slots.mjs";

const srv = await start({ latency: 0 });
let calls = 0;
const get = async (p) => { calls++; return (await fetch(srv.url + p)).json(); };
const post = (b) => fetch(srv.url + "/api/bookings", { method: "POST", body: JSON.stringify(b) });
const say = (label, r) => {
  console.log(label);
  if (r.ok) return console.log("  沒有衝突");
  console.log(`  ${r.conflict} 已經有人訂`);
  console.log(`  同一間：${r.sameRoom.join("、") || "當天沒有空檔"}`);
  console.log(`  同時段：${r.sameTime.join("、") || "其他房間也滿了"}`);
};

const rooms = await get("/api/rooms");
const want = { room: "taipei", date: "2026-12-03", start: "10:00", end: "11:00" };
const day = await get(`/api/bookings?date=${want.date}`);
say("怡君想訂 Taipei 12/03 10:00–11:00", check(want, day, rooms, { now: NOW }));
console.log(`  用了 ${calls} 次請求`);
say("接著訂 11:00–12:00（前一場剛好結束）", check({ ...want, start: "11:00", end: "12:00" }, day, rooms, { now: NOW }));

for (const [a, b] of [["08:00", "12:00"], ["12:00", "16:00"], ["16:00", "20:00"]]) await post({ room: "seoul", title: "占滿", date: "2026-12-08", start: a, end: b });
const full = await get("/api/bookings?date=2026-12-08");
say("想訂 Seoul 12/08 14:00–15:00，當天整間被訂滿", check({ room: "seoul", date: "2026-12-08", start: "14:00", end: "15:00" }, full, rooms, { now: NOW }));

console.log("預先檢查通過之後，別人搶先一步：");
const mine = { room: "tokyo", title: "提案", date: "2026-12-09", start: "10:00", end: "11:00" };
console.log("  檢查：", JSON.stringify(check(mine, await get("/api/bookings?date=2026-12-09"), rooms, { now: NOW })));
await post({ ...mine, title: "別人的會", owner: "bob" });
const res = await post(mine);
console.log("  送出：", res.status, JSON.stringify(await res.json()));
console.log("為了知道「有沒有空」，前端拿到的一筆資料：");
console.log(" ", JSON.stringify(day.find((b) => b.owner === "bob")));
await srv.close();
