// 會動的部分：一個 state、一個 update、一個 paint。其他地方不准改畫面。
import { addDays, type Booking, type Room } from "../../shared/domain.ts";
import { render, type View } from "./render.ts";
import { initial, type State } from "./state.ts";

const $ = (selector: string): HTMLElement => {
  const el = document.querySelector<HTMLElement>(selector);
  if (!el) throw new Error(`index.html 裡沒有 ${selector}`);
  return el;
};
const [date, query, status, board, caption] = [$("#date"), $("#query"), $("#status"), $("#board"), $("#picked")];

// ── 狀態 ───────────────────────────────────────────────────
let state = initial;
let shown: Partial<View> = {}; // 上次畫出去的樣子

function update(patch: Partial<State>): void {
  state = { ...state, ...patch };
  paint(render(state));
}

// ── 畫面：和上次比，不一樣的那塊才動 ─────────────────────────────
function paint(next: View): void {
  if (next.iso !== shown.iso) { date.dataset.date = next.iso; date.textContent = next.date; }
  if (next.status !== shown.status) status.innerHTML = next.status;
  if (next.caption !== shown.caption) caption.textContent = next.caption;
  const rebuilt = next.board !== shown.board;
  if (rebuilt) board.innerHTML = next.board;
  // 板子重建過，標記就跟著不見了，所以兩種情況都要重標。
  if (rebuilt || next.picked !== shown.picked) mark(next.picked);
  shown = next;
}

function mark(picked: State["picked"]): void {
  const old = board.querySelector(".slot.on");
  old?.classList.remove("on");
  old?.setAttribute("aria-pressed", "false");
  if (!picked) return;
  const el = board.querySelector(`[data-room="${CSS.escape(picked.room)}"] [data-start="${picked.start}"]`);
  el?.classList.add("on"); // 被搜尋藏起來的時候找不到，沒關係，state 還記得
  el?.setAttribute("aria-pressed", "true");
}

// ── 資料：同一時間只有一個有效的請求 ──────────────────────────────
let pending = new AbortController();

async function getJson<T>(path: string, signal: AbortSignal): Promise<T> {
  const res = await fetch(path, { signal });
  if (!res.ok) throw new Error(`${path}：${res.status}`); // fetch 遇到 500 不會丟例外
  return (await res.json()) as T; // 只相信、沒檢查；Ch 10 會補上
}

async function load(day: string): Promise<void> {
  pending.abort();
  const { signal } = (pending = new AbortController());
  update({ date: day, picked: null, bookings: [], status: "loading" });
  try {
    const [rooms, bookings] = await Promise.all([
      state.rooms.length ? state.rooms : getJson<Room[]>("/api/rooms", signal),
      getJson<Booking[]>(`/api/bookings?date=${day}`, signal),
    ]);
    update({ rooms, bookings, status: "ready" });
  } catch {
    if (!signal.aborted) update({ status: "failed" }); // 自己取消的，不是失敗
  }
}

// ── 事件：兩個監聽器，和會議室有幾間無關 ───────────────────────────
$("#app").addEventListener("click", (e) => {
  const hit = (e.target as Element).closest<HTMLElement>("#prev, #next, #retry, .slot"); // click 的 target 一定是元素
  if (!hit) return;
  if (hit.id === "prev") load(addDays(state.date, -1));
  else if (hit.id === "next") load(addDays(state.date, 1));
  else if (hit.id === "retry") load(state.date);
  else update({ picked: { room: hit.closest<HTMLElement>(".row")?.dataset.room ?? "", start: hit.dataset.start ?? "" } });
});
query.addEventListener("input", () => update({ query: (query as HTMLInputElement).value }));

load(state.date);
