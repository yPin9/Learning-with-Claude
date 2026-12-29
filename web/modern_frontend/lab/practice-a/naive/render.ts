// 第一版：state 進，整頁 HTML 出。
import { CLOSE, OPEN, SLOT, toMinutes, toTime, type Room } from "../../shared/domain.ts";
import type { State } from "./state.ts";

const SLOTS = Array.from({ length: (CLOSE - OPEN) / SLOT }, (_, i) => OPEN + i * SLOT);
const HOURS = `<div class="row hours"><span class="room"></span>${SLOTS.map((m) => `<span>${m % 60 ? "" : toTime(m).slice(0, 2)}</span>`).join("")}</div>`;

/** 使用者輸入的文字放進 HTML 之前一定要過這裡。 */
const esc = (s: string): string => s.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll('"', "&quot;");

// 沒有時區的日期：用 UTC 解讀，就要用 UTC 顯示（Ch 0 的「日期差一天」）
const dateText = new Intl.DateTimeFormat("zh-TW", { month: "long", day: "numeric", weekday: "short", timeZone: "UTC" });

export function render(s: State): string {
  const key = s.query.trim().toLowerCase();
  const rooms = s.rooms.filter((r) => r.name.toLowerCase().includes(key));
  const room = s.rooms.find((r) => r.id === s.picked?.room);
  const status = s.status === "loading" ? "讀取中…"
    : s.status === "failed" ? `讀不到預約 <button type="button" id="retry">再試一次</button>`
    : rooms.length ? "" : "沒有符合的會議室";
  return `<header>
    <h1>排程板</h1>
    <div class="days">
      <button type="button" id="prev">前一天</button>
      <strong id="date" data-date="${s.date}">${dateText.format(new Date(s.date))}</strong>
      <button type="button" id="next">後一天</button>
    </div>
    <label>找會議室 <input id="query" autocomplete="off" value="${esc(s.query)}" /></label>
    <span id="picked">${s.picked && room ? `已選 ${esc(room.name)} ${s.picked.start}` : ""}</span>
  </header>
  <p id="status" role="status">${status}</p>
  <section id="board">${HOURS}${rooms.map((r) => row(r, s)).join("")}</section>`;
}

function row(room: Room, s: State): string {
  const bookings = s.bookings.filter((b) => b.room === room.id);
  const slots = SLOTS.map((m) => {
    const taken = bookings.some((b) => m < toMinutes(b.end) && toMinutes(b.start) < m + SLOT);
    const time = toTime(m), on = s.picked?.room === room.id && s.picked.start === time;
    return `<button type="button" class="slot${on ? " on" : ""}" data-start="${time}" aria-pressed="${on}" aria-label="${esc(room.name)} ${time}"${s.status === "ready" && !taken ? "" : " disabled"}></button>`;
  });
  const blocks = bookings.map((b) => {
    const [from, to] = [b.start, b.end].map((t) => (toMinutes(t) - OPEN) / SLOT + 2);
    const who = b.bookedFor ? `<small>（${esc(b.bookedFor)}）</small>` : "";
    return `<div class="block" data-id="${b.id}" style="grid-column: ${from} / ${to}">${esc(b.title)}${who}</div>`;
  });
  return `<div class="row" data-room="${esc(room.id)}"><span class="room">${esc(room.name)}<small>${room.capacity} 人</small></span>${slots.join("")}${blocks.join("")}</div>`;
}
