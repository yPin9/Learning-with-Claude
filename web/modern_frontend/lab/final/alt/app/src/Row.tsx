import { memo } from "react";
import { CLOSE, OPEN, SLOT, toMinutes, toTime, type Room } from "../../shared/domain.ts";
import { useData, useShownDay } from "./BoardContext.tsx";
import { lift } from "./drag.ts";
import { Slot } from "./Slot.tsx";

export const SLOTS = Array.from({ length: (CLOSE - OPEN) / SLOT }, (_, i) => toTime(OPEN + i * SLOT));
const column = (t: string) => (toMinutes(t) - OPEN) / SLOT + 2;

export const Row = memo(function Row({ room }: { room: Room }) {
  const day = useShownDay(), { me } = useData();
  return (
    <div className="row" data-room={room.id}>
      <span className="room">{room.name}<small>{room.capacity} 人</small></span>
      {day.status === "ready" ? (
        <>
          {SLOTS.map((t) => <Slot key={t} room={room.id} start={t} />)}
          {day.rows.filter((b) => b.room === room.id).map((b) => (
            <div
              key={b.id} className={b.owner === me ? "block mine" : "block"} draggable={b.owner === me} onDragStart={(e) => lift(e, b)}
              data-id={b.id} data-start={b.start} data-end={b.end} style={{ gridColumn: `${column(b.start)} / ${column(b.end)}` }}
            >
              {b.title}{b.bookedFor && <small>（{b.bookedFor}）</small>}
            </div>
          ))}
        </>
      ) : <span className={`waiting ${day.status}`} /> /* 不知道就不畫空格，免得有人按下去 */}
    </div>
  );
});
