// 純函式：給定想訂的時段與當天的預約，回答「衝突嗎？附近有什麼可以訂？」不碰 DOM、不發請求。
const OPEN = 8 * 60, CLOSE = 20 * 60, STEP = 30;
const mins = (t) => { const [h, m] = t.split(":").map(Number); return h * 60 + m; };
const hhmm = (n) => `${String(Math.floor(n / 60)).padStart(2, "0")}:${String(n % 60).padStart(2, "0")}`;
const clash = (list, room, s, e) => list.find((b) => b.room === room && s < mins(b.end) && mins(b.start) < e); // 半開區間（R1）

export function check(want, bookings, rooms, { now = "", limit = 2 } = {}) {
  const s = mins(want.start), e = mins(want.end), len = e - s;
  const day = bookings.filter((b) => b.date === want.date);
  const free = (room, a) => a >= OPEN && a + len <= CLOSE && `${want.date}T${hhmm(a)}` >= now && !clash(day, room, a, a + len);
  const hit = clash(day, want.room, s, e);
  if (!hit) return { ok: true };
  const starts = []; // 其他開始時間，離原本想要的越近越前面；一樣近時先列晚的
  for (let a = OPEN; a + len <= CLOSE; a += STEP) if (free(want.room, a)) starts.push(a);
  starts.sort((x, y) => Math.abs(x - s) - Math.abs(y - s) || y - x);
  return {
    ok: false,
    conflict: `${hit.start}–${hit.end}`,
    sameRoom: starts.slice(0, limit).map((a) => `${hhmm(a)}–${hhmm(a + len)}`),
    sameTime: rooms.filter((r) => r.id !== want.room && free(r.id, s)).map((r) => `${r.name}（${r.capacity} 人，${r.equipment.join("、") || "無設備"}）`),
  };
}
