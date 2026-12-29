import { useState } from "react";
import type { Booking } from "../../shared/domain.ts";
import { useData, useSearch, useShownDay } from "./BoardContext.tsx";
import { EditDialog } from "./EditDialog.tsx";
import { formatDate } from "./format.ts";
import { probe } from "./probe.ts";
import { Row, SLOTS } from "./Row.tsx";
import { useVisibleRooms } from "./useVisibleRooms.ts";
import "./layer.css";

export function Board() {
  const { rooms, date, reload } = useData(), day = useShownDay();
  const visible = useVisibleRooms(rooms, useSearch().query);
  const [editing, setEditing] = useState<Booking | null>(null); // 點下去那一刻的樣子，之後板子更新也不跟著變
  probe("Board");
  const retry = <button id="retry" type="button" onClick={reload}>再試一次</button>;
  return (
    <div>
      <section id="board" aria-busy={day.status === "loading"}>
        <div className="row hours">
          <span className="room" />
          {SLOTS.map((t) => <span key={t}>{t.endsWith("00") ? t.slice(0, 2) : ""}</span>)}
        </div>
        {visible.map((room) => <Row key={room.id} room={room} onEdit={setEditing} />)}
      </section>
      <output id="board-state">
        {day.status === "loading" && `正在讀 ${formatDate(date)} 的預約…`}
        {day.status === "failed" && <>讀不到 {formatDate(date)} 的預約，所以不知道哪裡空著。{retry}</>}
        {day.status === "ready" && day.unreadable > 0 && <>有 {day.unreadable} 筆預約的資料看不懂，沒有畫出來。訂之前請先問行政。</>}
        {day.status === "ready" && day.old && <>剛才沒有更新成功，這可能不是最新的。{retry}</>}
      </output>
      {editing && <EditDialog key={editing.id} booking={editing} onClose={() => setEditing(null)} />}
    </div>
  );
}
