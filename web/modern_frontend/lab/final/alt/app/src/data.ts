// 練習 E 的參考解答，改了 useRooms：會議室讀不到時要說得出來。資料層：查詢快取（Ch 26）＋即時通知（Ch 30）＋版本檢查（Ch 25）。快取只放後端說過的話，猜測疊在上面。
import { QueryClient, queryOptions, useMutation, useMutationState, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import type { ApiError, Booking, Room } from "../../shared/domain.ts";
import { api, refused } from "./api.ts";
import type { Failure, Result } from "./client.ts";
import { explain } from "./errors.ts";
import { subscribe } from "./live.ts";

export type Day =
  | { status: "loading" }
  | { status: "failed" }
  | { status: "ready"; rows: Booking[]; unreadable: number; old: boolean };
export type Notice = { booking: Booking } & ({ is: "canceled"; text?: string } | { is: "restoring" } | { is: "failed" | "taken"; text: string });
export type Fields = Pick<Booking, "room" | "title" | "date" | "start" | "end">;
export type Saved = { is: "saved" } | { is: "stale"; theirs: Booking } | { is: "refused"; error: ApiError } | { is: "unsure" };

// ── 讀 ───────────────────────────────────────────────
class Failed extends Error { // 查詢快取用「丟出例外」表示失敗，用戶端用回傳值，在這裡轉換
  readonly failure: Failure;
  constructor(failure: Failure) { super(failure.code); this.failure = failure; }
}
function open<T>(r: Result<T>): T {
  if (r.ok) return r.data;
  throw new Failed(r.error);
}
const client = new QueryClient({
  defaultOptions: {
    // networkMode：預設在離線時「暫停」，畫面會一直停在讀取中，取消會看起來成功。寧可當場失敗、說出來。
    queries: { networkMode: "always", staleTime: 30_000, retry: (times, e) => times < 2 && !(e instanceof Failed && refused(e.failure)), retryDelay: (n) => 300 * 2 ** n },
    mutations: { networkMode: "always" },
  },
});
client.mount();

const limit = (signal: AbortSignal) => AbortSignal.any([signal, AbortSignal.timeout(10_000)]);
const dayOf = (date: string) => queryOptions({ queryKey: ["day", date], queryFn: async ({ signal }) => open(await api("GET /api/bookings", { query: { date }, signal: limit(signal) })) });
const allRooms = queryOptions({ queryKey: ["rooms"], queryFn: async ({ signal }) => open(await api("GET /api/rooms", { signal: limit(signal) })), staleTime: 600_000 });

/** 每一天都標成過期，畫面上這一天馬上重抓；抓到一半的舊讀取會被取消。 */
export const refresh = (): Promise<void> => client.invalidateQueries({ queryKey: ["day"] });

const NO_ROOMS: Room[] = [];
export function useRooms(): { rooms: Room[]; roomsFailed: boolean; retryRooms: () => void } {
  const { data, isError, refetch } = useQuery(allRooms, client);
  return { rooms: data ?? NO_ROOMS, roomsFailed: isError && !data, retryRooms: () => void refetch() };
}

export function useDay(date: string): Day {
  const { data, isError, isFetching } = useQuery(dayOf(date), client);
  const going = useMutationState({ filters: { mutationKey: CANCEL, status: "pending" }, select: (m) => (m.state.variables as Booking).id }, client); // 只有 useCancel 用這個 key
  if (data) return { status: "ready", rows: data.rows.filter((b) => !going.includes(b.id)), unreadable: data.unreadable, old: isError };
  return { status: isError && !isFetching ? "failed" : "loading" };
}

export function useLive(): number | null {
  const [lostAt, setLostAt] = useState<number | null>(null);
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout> | undefined;
    const stop = subscribe(() => void refresh(), (up) => {
      if (up) { clearTimeout(timer); timer = undefined; setLostAt(null); return; }
      const at = Date.now();
      timer ??= setTimeout(() => setLostAt(at), 2000); // 一下子就好的不說，免得大家學會忽略它。每次重試失敗都會來，只算第一次
    });
    return () => { stop(); clearTimeout(timer); };
  }, []);
  return lostAt;
}

// ── 取消與復原 ─────────────────────────────────────────
const CANCEL = ["cancel"];
/** 直接問後端這一筆還在不在。問不到就是不知道。 */
async function still(b: Booking): Promise<boolean | "unknown"> {
  await refresh();
  const now = await client.fetchQuery(dayOf(b.date)).catch(() => null);
  return now ? now.rows.some((x) => x.id === b.id) : "unknown";
}
export function useCancel(): { notices: Notice[]; cancel: (b: Booking) => void; undo: (b: Booking) => void } {
  const [notices, setNotices] = useState<Notice[]>([]);
  /** 一筆預約一則，新的取代舊的；給 null 就是拿掉。 */
  const say = (b: Booking, n: Notice | null) => setNotices((all) => [...all.filter((x) => x.booking.id !== b.id), ...(n ? [n] : [])]);
  // 說明寫在 useMutation 的選項裡，才會每一筆都執行；寫在 mutate() 的第二個參數，只有最後一筆會。
  const cancel = useMutation({
    mutationKey: CANCEL,
    mutationFn: async (booking: Booking): Promise<Notice> => {
      const r = await api("DELETE /api/bookings/:id", { params: { id: booking.id } });
      const left = await still(booking); // 重抓完成才算結束，中間不會閃
      if (r.ok || r.error.code === "E-4040" || left === false) {
        // 後端已經說取消了。重抓剛好失敗時，快取裡還有舊的那一筆，要拿掉，不然它會跑回來。
        client.setQueryData(dayOf(booking.date).queryKey, (d) => d && { ...d, rows: d.rows.filter((b) => b.id !== booking.id) });
        return { booking, is: "canceled" };
      }
      return { booking, is: "failed", text: left === true ? "沒有取消成功，請再試一次。" : "連不上伺服器，不確定有沒有取消。連上後請再看一次。" };
    },
    onMutate: (b) => say(b, null),
    onSuccess: (n) => say(n.booking, n),
  }, client);
  const undo = useMutation({
    mutationFn: async (b: Booking): Promise<Notice | null> => {
      const { room, title, date, start, end, bookedFor } = b, body = { room, title, date, start, end, bookedFor };
      const r = await api("POST /api/bookings", { body, headers: { "idempotency-key": `undo-${b.id}` } }); // 同一筆的復原不管送幾次，只會訂一次
      await refresh();
      if (r.ok) return null;
      if (!refused(r.error)) return { booking: b, is: "canceled", text: "剛才沒有收到回應，不確定有沒有訂回，可以再按一次。" };
      return { booking: b, is: "taken", text: `訂不回來。${explain(r.error, body).text}` };
    },
    onMutate: (b) => say(b, { booking: b, is: "restoring" }),
    onSuccess: (n, b) => say(b, n),
  }, client);
  return { notices, cancel: cancel.mutate, undo: undo.mutate };
}

// ── 修改 ─────────────────────────────────────────────
// 一起才有意義的欄位綁成一組。只改結束時間，也算決定了整個時段（Ch 25）。
const GROUPS = [["title"], ["room", "date", "start", "end"]] as const;
/** 使用者動過的那幾組。 */
function touched(base: Fields, mine: Fields): Partial<Fields> {
  const groups = GROUPS.filter((keys) => keys.some((k) => mine[k] !== base[k]));
  return Object.fromEntries(groups.flat().map((k) => [k, mine[k]]));
}
export const rebase = (base: Booking, mine: Fields, theirs: Booking): Fields => ({ ...theirs, ...touched(base, mine) });

export async function save(base: Booking, mine: Fields): Promise<Saved> {
  const body = touched(base, mine);
  if (Object.keys(body).length === 0) return { is: "saved" };
  const r = await api("PATCH /api/bookings/:id", { params: { id: base.id }, body, headers: { "if-match": String(base.version) } });
  void refresh();
  if (r.ok) return { is: "saved" };
  if (!refused(r.error)) return { is: "unsure" };
  if (r.error.code !== "E-4120") return { is: "refused", error: r.error };
  const { current } = r.error;
  // 上次其實改到了，只是回應弄丟：後端現在的內容就是我要的，不必拿自己的修改來問自己。
  const done = Object.entries(body).every(([k, v]) => current[k as keyof Fields] === v);
  return done ? { is: "saved" } : { is: "stale", theirs: current };
}
