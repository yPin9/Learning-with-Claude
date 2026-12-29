// 寫法不同的一份：瀏覽器內建的拖放、清單裡的「調整」按鈕、嵌在頁面裡的面板（沒有用 <dialog>）。
import { useState, type DragEvent } from "react";
import type { Booking } from "../../shared/domain.ts";
import { AdjustPanel } from "./AdjustPanel.tsx";
import { useData, useSearch, useShownDay } from "./BoardContext.tsx";
import { save, type Fields, type Saved } from "./data.ts";
import { allow, land, release } from "./drag.ts";
import { ErrorBoundary } from "./ErrorBoundary.tsx";
import { formatDate } from "./format.ts";
import { MyList } from "./MyList.tsx";
import { probe } from "./probe.ts";
import { Row, SLOTS } from "./Row.tsx";
import { useVisibleRooms } from "./useVisibleRooms.ts";
import "./layer.css";
import "./adjust.css";

export type Editing = { booking: Booking; tried?: { mine: Fields; result: Saved } };

export function Board() {
  const { rooms, roomsFailed, retryRooms, date, reload } = useData(), day = useShownDay();
  const visible = useVisibleRooms(rooms, useSearch().query);
  const [editing, setEditing] = useState<Editing | null>(null);
  const [said, setSaid] = useState("");
  probe("Board");
  const retry = <button id="retry" type="button" onClick={reload}>再試一次</button>;

  async function drop(e: DragEvent) {
    const to = land(e);
    if (!to) return;
    const { booking, ...place } = to, mine: Fields = { ...booking, ...place };
    const result = await save(booking, mine);
    if (result.is === "saved") done(booking, mine); else setEditing({ booking, tried: { mine, result } });
  }
  function done(b: Booking, to: Fields) {
    setEditing(null);
    setSaid(`「${b.title}」改到 ${rooms.find((r) => r.id === to.room)?.name ?? to.room} ${to.start}–${to.end}`);
    document.querySelector<HTMLElement>(`#mine li[data-id="${b.id}"] .adjust`)?.focus();
  }
  function close(b: Booking) {
    setEditing(null);
    document.querySelector<HTMLElement>(`#mine li[data-id="${b.id}"] .adjust`)?.focus();
  }

  return (
    <div>
      <section id="board" aria-label="會議室時段" aria-busy={day.status === "loading"} onDragOver={allow} onDrop={(e) => void drop(e)} onDragEnd={release}>
        <div className="row hours">
          <span className="room" />
          {SLOTS.map((t) => <span key={t}>{t.endsWith("00") ? t.slice(0, 2) : ""}</span>)}
        </div>
        {visible.map((room) => <Row key={room.id} room={room} />)}
      </section>
      <output id="board-state">
        {roomsFailed && <>會議室清單讀不到。<button type="button" onClick={retryRooms}>再試一次</button></>}
        {day.status === "loading" && `正在讀 ${formatDate(date)} 的預約…`}
        {day.status === "failed" && <>讀不到 {formatDate(date)} 的預約，所以不知道哪裡空著。{retry}</>}
        {day.status === "ready" && day.unreadable > 0 && <>有 {day.unreadable} 筆預約的資料看不懂，沒有畫出來。訂之前請先問行政。</>}
        {day.status === "ready" && day.old && <>剛才沒有更新成功，這可能不是最新的。{retry}</>}
      </output>
      <output id="moved-to">{said}</output>
      {editing && <AdjustPanel key={editing.booking.id} {...editing} onSaved={(to) => done(editing.booking, to)} onClose={() => close(editing.booking)} />}
      <ErrorBoundary name="我的預約"><MyList onAdjust={(booking) => setEditing({ booking })} /></ErrorBoundary>
    </div>
  );
}
