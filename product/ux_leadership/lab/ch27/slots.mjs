// 同一個需求「時段被占，給我三個替代時段」，用四種做法各做一次，量請求數、時間、位元組與外洩的資料。
import { startBff } from "./bff.mjs";

const want = { room: "taipei", title: "客戶會議", date: "2026-12-03", start: "10:00", end: "11:00", people: 4 };
const RTT = 150, LATENCY = 800; // 假設：每個請求 150 ms 網路；寫入另加 app 預設的 800 ms
const post = (url, b) => fetch(url + "/api/bookings", { method: "POST", body: JSON.stringify(b) }).then(async (r) => [r.status, await r.json()]);
const get = (url, p) => fetch(url + p).then((r) => r.json());
const hhmm = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
const mins = (t) => { const [h, m] = t.split(":").map(Number); return h * 60 + m; };

const ways = {
  // 使用者自己一格一格試：畫面只說「作業失敗」，只好把時間往後挪再送一次
  "A 只會送出再試": async (url) => {
    let [s, b] = await post(url, want), t = 600;
    while (s !== 201) { t += 30; [s, b] = await post(url, { ...want, start: hhmm(t), end: hhmm(t + 60) }); }
    return [{ room: b.room, start: b.start, end: b.end }];
  },
  // 前端抓回當天全部預約，自己算空檔（規則在前端再寫一份）
  "B 前端自己算": async (url) => {
    await post(url, want);
    const [rooms, bookings] = await Promise.all([get(url, "/api/rooms"), get(url, `/api/bookings?date=${want.date}`)]);
    const out = [];
    for (const r of rooms) if (r.capacity >= want.people) for (let m = 480; m + 60 <= 1200; m += 30)
      if (!bookings.some((x) => x.room === r.id && m < mins(x.end) && mins(x.start) < m + 60)) out.push({ room: r.id, start: hhmm(m), end: hhmm(m + 60), away: Math.abs(m - 600) });
    return out.sort((a, b) => a.away - b.away || (b.room === want.room) - (a.room === want.room)).slice(0, 3).map(({ away, ...s }) => s);
  },
  "C 另問 /api/slots": async (url) => {
    await post(url, want);
    return get(url, `/api/slots?${new URLSearchParams(want)}`);
  },
  "D 409 直接附替代": async (url) => (await post(url, want))[1].alternatives,
};

console.log("[需求] Taipei 12/03 10:00–11:00，4 人；該時段已有週會");
for (const [name, fn] of Object.entries(ways)) {
  const s = await startBff({ rtt: RTT, latency: LATENCY });
  const t0 = performance.now();
  const got = await fn(s.url);
  const ms = Math.round((performance.now() - t0) / 100) / 10;
  const leak = s.log.filter((l) => l.call.startsWith("GET")).some((l) => l.text.includes('"title"'));
  console.log(`${name}  請求 ${s.log.length} 次  ${ms.toFixed(1)} 秒  別人的會議主旨送到瀏覽器：${leak ? "有" : "沒有"}`);
  console.log(`    ${got.map((g) => `${g.room} ${g.start}–${g.end}`).join("、")}`);
  await s.close();
}

console.log("[一年後] 公司把關門時間改成 18:00，只改了後端；使用者要訂 17:30–18:30");
for (const name of ["B", "C"]) {
  const s = await startBff({ closeAt: "18:00" });
  const late = { ...want, date: "2026-12-07", start: "17:30", end: "18:30" };
  const oldClient = async () => { // B 的規則寫死 20:00，算出來「沒有衝突」就推薦
    const bookings = await get(s.url, `/api/bookings?date=${late.date}`);
    return bookings.some((x) => x.room === late.room && 1050 < mins(x.end) && mins(x.start) < 1110) ? null : late;
  };
  const pick = name === "B" ? await oldClient() : (await get(s.url, `/api/slots?${new URLSearchParams(late)}`))[0];
  const [st, body] = await post(s.url, { ...late, ...pick });
  console.log(`${name}  推薦 ${pick.room} ${pick.start}–${pick.end} → 送出得到 ${st} ${body.code ?? "訂到"} ${body.rule ?? ""}`.trimEnd());
  await s.close();
}
