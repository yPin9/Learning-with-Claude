// 另一種寫法：沒有查詢函式庫，自己管一張「日期 → 內容」的表；第一次讀取交給 <Suspense>。
import { use, useEffect, useSyncExternalStore } from "react";
import { toMinutes, type ApiError, type Booking, type Room } from "../../shared/domain.ts";
import { getRooms } from "./api.ts";

export type Day = { status: "loading" } | { status: "failed" } | { status: "ready"; rows: Booking[]; unreadable: number; old: boolean };
export type Notice = { booking: Booking } & ({ is: "canceled"; text?: string } | { is: "restoring" } | { is: "failed" | "taken"; text: string });
export type Fields = Pick<Booking, "room" | "title" | "date" | "start" | "end">;
export type Saved = { is: "saved" } | { is: "stale"; theirs: Booking } | { is: "refused"; error: ApiError } | { is: "unsure" };

// ── 一個很小的外部 store：任何東西變了就通知所有人 ──────────────
const listeners = new Set<() => void>();
const subscribe = (fn: () => void) => { listeners.add(fn); return () => { listeners.delete(fn); }; };
const tell = () => { for (const fn of listeners) fn(); };
let lostAt: number | null = null, notices: Notice[] = [], going: ReadonlySet<number> = new Set();

type Answer = { status: number; body: unknown } | null; // null：沒有收到，或收到的不是 JSON
async function send(method: string, path: string, body?: object, headers: Record<string, string> = {}, signal?: AbortSignal): Promise<Answer> {
  try {
    const res = await fetch(path, { method, headers: { "content-type": "application/json", ...headers }, ...(body && { body: JSON.stringify(body) }), ...(signal && { signal }) });
    return { status: res.status, body: await res.json() };
  } catch { return null; }
}
const pause = (ms: number) => new Promise((r) => setTimeout(r, ms));

// ── 讀 ───────────────────────────────────────────────
/** first：第一次有結果時完成，不論成敗。一天只有一個，交給 use() 的永遠是同一個。 */
type Entry = { day: Day | null; first: PromiseWithResolvers<void>; asking: Promise<void> | null; again: boolean; stale: boolean; stop: AbortController };
const days = new Map<string, Entry>();
let shown = "";

function isBooking(v: unknown): v is Booking {
  const b = v as Partial<Record<keyof Booking, unknown>> | null; // 下面逐欄檢查
  return typeof b?.id === "number" && typeof b.version === "number" && typeof b.start === "string" && typeof b.end === "string" && toMinutes(b.start) < toMinutes(b.end) && typeof b.title === "string" && typeof b.room === "string" && typeof b.owner === "string";
}
/** 讀一次，最多試三次。有一筆看不懂，就當成整天讀不到。 */
async function read(date: string, signal: AbortSignal): Promise<Booking[] | null> {
  for (let i = 0; i < 3 && !signal.aborted; i++) {
    if (i) await pause(250 * i);
    const r = await send("GET", `/api/bookings?date=${date}`, undefined, {}, signal);
    if (r?.status === 200) return Array.isArray(r.body) && r.body.every(isBooking) ? r.body : null;
  }
  return null;
}
function entry(date: string): Entry {
  let e = days.get(date);
  if (!e) { e = { day: null, first: Promise.withResolvers(), asking: null, again: false, stale: false, stop: new AbortController() }; days.set(date, e); }
  return e;
}
/** 問後端。正在問的話，記下「問完再問一次」：途中那份可能是變動之前的。 */
function ask(date: string): Promise<void> {
  const e = entry(date);
  if (e.asking) { e.again = true; return e.asking; }
  return (e.asking = (async () => {
    do {
      e.again = false; e.stale = false;
      const rows = await read(date, e.stop.signal);
      if (e.stop.signal.aborted) return;
      e.day = rows ? { status: "ready", rows, unreadable: 0, old: false } : e.day?.status === "ready" ? { ...e.day, old: true } : { status: "failed" };
      e.first.resolve();
      tell();
    } while (e.again);
    e.asking = null;
  })());
}
/** 換到某一天。其他還沒有內容的日子沒有人要了，停掉並忘記。 */
export function show(date: string): void {
  shown = date;
  for (const [d, e] of days) if (d !== date && !e.day) { e.stop.abort(); days.delete(d); }
  const e = entry(date);
  if (!e.day || e.stale) void ask(date);
}
export function refresh(): void {
  for (const e of days.values()) e.stale = true;
  void ask(shown);
}
export const peek = (date: string): Day | null => days.get(date)?.day ?? null;
/** 這一天的內容。從來沒有拿到過，就把 Promise 交給 <Suspense>。 */
export function useDay(date: string): Day {
  const day = useSyncExternalStore(subscribe, () => peek(date)), gone = useSyncExternalStore(subscribe, () => going);
  if (!peek(date) && !entry(date).asking) void ask(date);
  use(entry(date).first.promise); // 每次渲染都要呼叫，不能有內容就跳過
  if (!day) return { status: "loading" };
  return day.status === "ready" ? { ...day, rows: day.rows.filter((b) => !gone.has(b.id)) } : day;
}

let rooms: Room[] = [];
export function useRooms(): Room[] {
  useEffect(() => { if (!rooms.length) void getRooms().then((r) => { rooms = r; tell(); }, () => {}); }, []);
  return useSyncExternalStore(subscribe, () => rooms);
}

// ── 即時通知：每個分頁自己一條連線 ──────────────────────────
export function useLive(): number | null {
  useEffect(() => {
    let source: EventSource, timer = 0, later = 0, quiet = 0;
    const soon = () => { later ||= window.setTimeout(() => { later = 0; refresh(); }, 200); }; // 先等一下，把同一陣的通知收成一次
    const open = () => {
      source = new EventSource("/api/events");
      source.onopen = () => { clearTimeout(quiet); quiet = 0; lostAt = null; tell(); soon(); };
      source.addEventListener("change", soon);
      source.onerror = () => { source.close(); const at = Date.now(); quiet ||= window.setTimeout(() => { lostAt = at; tell(); }, 1500); timer = window.setTimeout(open, 700 + Math.random() * 600); };
    };
    open();
    return () => { source.close(); clearTimeout(timer); clearTimeout(later); clearTimeout(quiet); };
  }, []);
  return useSyncExternalStore(subscribe, () => lostAt);
}

// ── 寫 ───────────────────────────────────────────────
const say = (id: number, n: Notice | null) => { notices = [...notices.filter((x) => x.booking.id !== id), ...(n ? [n] : [])]; tell(); };
const listed = (b: Booking) => { const d = peek(b.date); return d?.status === "ready" && !d.old ? d.rows.some((x) => x.id === b.id) : null; };

async function cancel(b: Booking): Promise<void> {
  going = new Set([...going, b.id]); say(b.id, null);
  const r = await send("DELETE", `/api/bookings/${b.id}`);
  await ask(b.date);
  const gone = r?.status === 200 || r?.status === 404 || listed(b) === false, e = entry(b.date);
  if (gone && e.day?.status === "ready") e.day = { ...e.day, rows: e.day.rows.filter((x) => x.id !== b.id) };
  going = new Set([...going].filter((id) => id !== b.id));
  say(b.id, gone ? { booking: b, is: "canceled" } : { booking: b, is: "failed", text: "沒有取消成功，請再試一次。" });
}
async function undo(b: Booking): Promise<void> {
  if (!notices.some((n) => n.booking.id === b.id && n.is === "canceled")) return; // 第二下
  say(b.id, { booking: b, is: "restoring" });
  const { room, title, date, start, end, bookedFor } = b;
  const r = await send("POST", "/api/bookings", { room, title, date, start, end, bookedFor }, { "idempotency-key": `undo-${b.id}` });
  await ask(date);
  if (r?.status === 201) return say(b.id, null);
  const { conflict } = (r?.body ?? {}) as Partial<ApiError>; // 只拿來組一句話，沒有就用通用的說法
  say(b.id, r && r.status < 500 ? { booking: b, is: "taken", text: conflict ? `${conflict.start}–${conflict.end} 被別人訂走了。` : "這個時段不能訂了。" } : { booking: b, is: "canceled", text: "不確定有沒有訂回，請再按一次。" });
}
export const useCancel = () => ({ notices: useSyncExternalStore(subscribe, () => notices), cancel, undo });

const TIME = ["room", "date", "start", "end"] as const;
const sameTime = (a: Fields, b: Fields) => TIME.every((k) => a[k] === b[k]);
export function rebase(base: Booking, mine: Fields, theirs: Booking): Fields {
  const time = sameTime(mine, base) ? theirs : mine, { room, date, start, end } = time;
  return { title: mine.title === base.title ? theirs.title : mine.title, room, date, start, end };
}
export async function save(base: Booking, mine: Fields): Promise<Saved> {
  const { room, title, date, start, end } = mine; // 帶著版本送整筆：版本對得上，就不會蓋掉別人的
  const r = await send("PATCH", `/api/bookings/${base.id}`, { room, title, date, start, end }, { "if-match": String(base.version) });
  refresh();
  if (!r || r.status >= 500) return { is: "unsure" };
  if (r.status === 200) return { is: "saved" };
  const error = r.body as ApiError, theirs = error.current; // 4xx 都照約定的格式
  if (error.code !== "E-4120" || !theirs) return { is: "refused", error };
  const wanted = rebase(base, mine, theirs);
  return sameTime(wanted, theirs) && wanted.title === theirs.title ? { is: "saved" } : { is: "stale", theirs };
}
