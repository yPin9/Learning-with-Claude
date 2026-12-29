// 純函式：state 進，幾段字串出。不碰 document，所以在 Node 裡也能測。
import { CLOSE, OPEN, SLOT, toMinutes, toTime, type Booking, type Room } from "../../shared/domain.ts";
import type { State } from "./state.ts";

/** 畫面切成幾塊，每塊各自更新。picked 不放進 board：選一格不該換掉整塊板子。 */
export type View = { iso: string; date: string; status: string; board: string; picked: State["picked"]; caption: string };

const SLOTS = Array.from({ length: (CLOSE - OPEN) / SLOT }, (_, i) => OPEN + i * SLOT);
const HOURS = `<div class="row hours"><span class="room"></span>${SLOTS.map((m) => `<span>${m % 60 ? "" : toTime(m).slice(0, 2)}</span>`).join("")}</div>`;

/** 使用者輸入的文字放進 HTML 之前一定要過這裡。 */
const esc = (s: string): string => s.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll('"', "&quot;");

// 沒有時區的日期：用 UTC 解讀，就要用 UTC 顯示（Ch 0 的「日期差一天」）
const dateText = new Intl.DateTimeFormat("zh-TW", { month: "long", day: "numeric", weekday: "short", timeZone: "UTC" });

export function render(s: State): View {
  const key = s.query.trim().toLowerCase();
  const rooms = s.rooms.filter((r) => r.name.toLowerCase().includes(key));
  const room = s.rooms.find((r) => r.id === s.picked?.room);
  return {
    iso: s.date,
    date: dateText.format(new Date(s.date)),
    status: s.status === "loading" ? "讀取中…"
      : s.status === "failed" ? `讀不到預約 <button type="button" id="retry">再試一次</button>`
      : rooms.length ? "" : "沒有符合的會議室",
    board: HOURS + rooms.map((r) => row(r, s.bookings.filter((b) => b.room === r.id), s.status === "ready")).join(""),
    picked: s.picked,
    caption: s.picked && room ? `已選 ${room.name} ${s.picked.start}` : "",
  };
}

function row(room: Room, bookings: Booking[], ready: boolean): string {
  const slots = SLOTS.map((m) => {
    const taken = bookings.some((b) => m < toMinutes(b.end) && toMinutes(b.start) < m + SLOT);
    const time = toTime(m);
    return `<button type="button" class="slot" data-start="${time}" aria-pressed="false" aria-label="${esc(room.name)} ${time}"${ready && !taken ? "" : " disabled"}></button>`;
  });
  const blocks = bookings.map((b) => {
    const [from, to] = [b.start, b.end].map((t) => (toMinutes(t) - OPEN) / SLOT + 2);
    const who = b.bookedFor ? `<small>（${esc(b.bookedFor)}）</small>` : "";
    return `<div class="block" data-id="${b.id}" style="grid-column: ${from} / ${to}">${esc(b.title)}${who}</div>`;
  });
  return `<div class="row" data-room="${esc(room.id)}"><span class="room">${esc(room.name)}<small>${room.capacity} 人</small></span>${slots.join("")}${blocks.join("")}</div>`;
}
