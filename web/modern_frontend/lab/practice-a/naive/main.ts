// 第一版：每次 state 變了，整頁重來。資料與事件的部分和參考解答相同。
import { addDays, type Booking, type Room } from "../../shared/domain.ts";
import { render } from "./render.ts";
import { initial, type State } from "./state.ts";

const $ = (selector: string): HTMLElement => {
  const el = document.querySelector<HTMLElement>(selector);
  if (!el) throw new Error(`index.html 裡沒有 ${selector}`);
  return el;
};
const app = $("#app");

// ── 狀態 ───────────────────────────────────────────────────
let state = initial;

function update(patch: Partial<State>): void {
  state = { ...state, ...patch };
  app.innerHTML = render(state);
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
app.addEventListener("click", (e) => {
  const hit = (e.target as Element).closest<HTMLElement>("#prev, #next, #retry, .slot"); // click 的 target 一定是元素
  if (!hit) return;
  if (hit.id === "prev") load(addDays(state.date, -1));
  else if (hit.id === "next") load(addDays(state.date, 1));
  else if (hit.id === "retry") load(state.date);
  else update({ picked: { room: hit.closest<HTMLElement>(".row")?.dataset.room ?? "", start: hit.dataset.start ?? "" } });
});
app.addEventListener("input", (e) => update({ query: (e.target as HTMLInputElement).value })); // 整頁只有一個輸入框

load(state.date);
