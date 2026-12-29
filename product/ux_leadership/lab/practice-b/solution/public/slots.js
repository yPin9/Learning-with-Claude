// 替代時段。suggest() 是純函式：排序寫在這裡，規則由呼叫的人用 ok() 傳進來，所以前端與後端可以共用同一份。
const mins = (t) => { const [h, m] = t.split(":").map(Number); return h * 60 + m; };
const hhmm = (n) => `${String(Math.floor(n / 60)).padStart(2, "0")}:${String(n % 60).padStart(2, "0")}`;
const STEP = 30, EACH = 2; // 每半小時試一次；同時段與同一間各列兩個（作者的判斷）
export const same = (a, b) => Boolean(a) && a.room === b.room && a.start === b.start && a.end === b.end;

// 想要的時段空著，就只回那一筆；被占就先列同時段的別間，再列同一間的別的時間；一個都沒有就回空陣列。
export function suggest(want, rooms, ok) {
  const s = mins(want.start), len = mins(want.end) - s;
  const at = (room, m) => ({ room, start: hhmm(m), end: hhmm(m + len) });
  const free = (c) => ok({ ...want, ...c });
  if (free(at(want.room, s))) return [at(want.room, s)];
  const cap = (id) => rooms.find((r) => r.id === id)?.capacity ?? 0, size = cap(want.room);
  const others = rooms.filter((r) => r.id !== want.room) // 坐得下的排前面，大小越接近越前面
    .sort((a, b) => (b.capacity >= size) - (a.capacity >= size) || Math.abs(a.capacity - size) - Math.abs(b.capacity - size));
  const times = [];
  for (let m = 0; m + len < 1440; m += STEP) if (m !== s) times.push(m);
  times.sort((a, b) => Math.abs(a - s) - Math.abs(b - s) || b - a);
  const sameTime = others.map((r) => at(r.id, s)).filter(free).slice(0, EACH);
  const sameRoom = times.map((m) => at(want.room, m)).filter(free).slice(0, EACH);
  if (sameTime.length || sameRoom.length) return [...sameTime, ...sameRoom];
  return times.flatMap((m) => others.map((r) => at(r.id, m))).filter(free).slice(0, EACH); // 別間、別的時間
}

// ↓ 後端有 /api/slots 之後，從這裡到 fallback() 結束都可以刪掉。
export function localRule(c, now) { // app/server.mjs 的 validate() 抄本，只抄和時間有關的規則
  if (`${c.date}T${c.start}` < now) return { field: "start", rule: "past" };
  if (mins(c.end) <= mins(c.start)) return { field: "end", rule: "R2" };
  if (mins(c.start) < 480 || mins(c.end) > 1200) return { field: "start", rule: "R3" };
  if (mins(c.end) - mins(c.start) > 240) return { field: "end", rule: "P1" };
  return null;
}
async function fallback(want, now) {
  const [rooms, day] = await Promise.all([get("/api/rooms"), get(`/api/bookings?date=${want.date}`)]); // 別人的主旨也會一起下載
  const error = localRule(want, now);
  if (error) return { error };
  const taken = (c) => day.some((b) => b.room === c.room && mins(c.start) < mins(b.end) && mins(b.start) < mins(c.end));
  return { list: suggest(want, rooms, (c) => !localRule(c, now) && !taken(c)) };
}

async function get(path) { const r = await fetch(path); if (!r.ok) throw new Error(`${path} ${r.status}`); return r.json(); }
let hasApi = true; // 問過一次是 404，這一頁就不再問

// 回傳 { list }，或違反規則時的 { error }。查不到就丟出例外，由畫面說明「無法預先檢查」。
export async function lookup(want, now) {
  if (hasApi) {
    const { room, date, start, end } = want;
    const res = await fetch(`/api/slots?${new URLSearchParams({ room, date, start, end })}`);
    if (res.ok) return { list: await res.json() };
    if (res.status === 400) return { error: await res.json() };
    if (res.status !== 404) throw new Error(`/api/slots ${res.status}`);
    hasApi = false;
  }
  return fallback(want, now);
}

// 這個時段是不是自己訂走的？只查自己的預約。
export const ownBooking = async (want) =>
  (await get(`/api/bookings?owner=alice&room=${want.room}&date=${want.date}`)).find((b) => mins(want.start) < mins(b.end) && mins(b.start) < mins(want.end));
