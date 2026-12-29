import { memo } from "react";
import { CLOSE, OPEN, SLOT, toTime, type Room } from "../../shared/domain.ts";
import type { Opened } from "./Board.tsx";
import { useData } from "./BoardContext.tsx";
import { column, covers, toCells, type Cell } from "./cells.ts";
import { Slot } from "./Slot.tsx";

export const SLOTS = Array.from({ length: (CLOSE - OPEN) / SLOT }, (_, i) => toTime(OPEN + i * SLOT));

/** at：Tab 停留點落在這一列的哪個時間；不在這一列就是 null。沿用 Ch 18 的做法，只傳原始值，memo 才有用。 */
type Props = {
  room: Room; index: number; picked: string | null; at: string | null; onOpen: (o: Opened) => void;
  /** 拖曳中的預約會落在這一列的哪裡；不在這一列就是 undefined。 */
  ghostStart?: string | undefined; ghostEnd?: string | undefined;
};
export const Row = memo(function Row({ room, index, picked, at, onOpen, ghostStart, ghostEnd }: Props) {
  const { bookings, loading, failed } = useData();
  const unknown = loading || failed; // 不知道和空著是兩回事：不畫出可以按的空格
  const cells = unknown ? [] : toCells(bookings.filter((b) => b.room === room.id));
  return (
    <div className="row" role="row" aria-rowindex={index} data-room={room.id}>
      <span className="room" role="rowheader" aria-colindex={1}>{room.name}<small>{room.capacity} 人</small></span>
      {unknown && <span className={failed ? "waiting failed" : "waiting"} role="gridcell" aria-colindex={2} aria-colspan={SLOTS.length}><span className="sr-only">{failed ? "讀不到" : "讀取中"}</span></span>}
      {cells.map((c) => {
        const stop = at !== null && covers(c, at);
        return c.bookings.length
          ? <Block key={c.start} name={room.name} cell={c} stop={stop} onOpen={onOpen} />
          : <Slot key={c.start} room={room.id} name={room.name} start={c.start} end={c.end} on={picked === c.start} stop={stop} />;
      })}
      {ghostStart && ghostEnd && <span className="ghost" aria-hidden="true" style={{ gridColumn: `${column(ghostStart)} / ${column(ghostEnd)}` }}>{ghostStart}–{ghostEnd}</span>}
    </div>
  );
});

/** 已經有人訂的時段，寬度是好幾格。內容常常被截斷，按下去看完整的。 */
function Block({ name, cell, stop, onOpen }: { name: string; cell: Cell; stop: boolean; onOpen: (o: Opened) => void }) {
  const { me } = useData();
  const first = cell.bookings[0]!; // Row 只在有預約時才用 Block
  const from = column(cell.start), to = column(cell.end), own = cell.bookings.length === 1 && first.owner === me; // 兩筆擠在同一格時，不猜要動哪一筆
  const titles = cell.bookings.map((b) => b.title + (b.bookedFor ? `（${b.bookedFor}）` : "")).join("、");
  return (
    <button
      type="button" role="gridcell" className={first.owner === me ? "block mine" : "block"} style={{ gridColumn: `${from} / ${to}` }}
      data-id={first.id} data-adjust={own ? first.id : undefined} data-start={cell.start} data-end={cell.end} aria-colindex={from} aria-colspan={to - from}
      aria-label={`${name} ${cell.start} 到 ${cell.end}，${titles}`} aria-haspopup="dialog" tabIndex={stop ? 0 : -1} onClick={() => onOpen({ booking: first })}
    >
      {titles}
    </button>
  );
}
