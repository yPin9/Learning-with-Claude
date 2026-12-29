import { memo, useEffect, useRef, useState } from "react";
import { CLOSE, OPEN, SLOT, toTime, type Room } from "../../shared/domain.ts";
import { useData } from "./BoardContext.tsx";
import { column, covers, toCells, type Cell } from "./cells.ts";
import { Slot } from "./Slot.tsx";

export const SLOTS = Array.from({ length: (CLOSE - OPEN) / SLOT }, (_, i) => toTime(OPEN + i * SLOT));

/** at：Tab 停留點落在這一列的哪個時間；不在這一列就是 null。沿用 Ch 18 的做法，只傳原始值，memo 才有用。 */
type Props = { room: Room; index: number; picked: string | null; at: string | null; onOpen: (id: number) => void };
export const Row = memo(function Row({ room, index, picked, at, onOpen }: Props) {
  const cells = toCells(useData().bookings.filter((b) => b.room === room.id));
  return (
    <div className="row" role="row" aria-rowindex={index} data-room={room.id}>
      <span className="room" role="rowheader" aria-colindex={1}>{room.name}<small>{room.capacity} 人</small></span>
      {cells.map((c) => {
        const stop = at !== null && covers(c, at);
        return c.bookings.length
          ? <Block key={c.start} name={room.name} cell={c} stop={stop} onOpen={onOpen} />
          : <Slot key={c.start} room={room.id} name={room.name} start={c.start} end={c.end} on={picked === c.start} stop={stop} />;
      })}
    </div>
  );
});

/** 已經有人訂的時段，寬度是好幾格。內容常常被截斷，按下去看完整的。 */
function Block({ name, cell, stop, onOpen }: { name: string; cell: Cell; stop: boolean; onOpen: (id: number) => void }) {
  const { me } = useData();
  const first = cell.bookings[0]!; // Row 只在有預約時才用 Block
  const from = column(cell.start), to = column(cell.end);
  const box = useRef<HTMLButtonElement>(null);
  const [cut, setCut] = useState(false); // 文字放不下時，滑鼠停留可以看到全文
  useEffect(() => {
    const el = box.current!; // effect 執行時一定已經放進畫面
    const measure = () => setCut(el.scrollWidth > el.clientWidth);
    measure();
    window.addEventListener("resize", measure); // 錯在這裡：沒有 return 一個移除它的函式
  }, []);
  const titles = cell.bookings.map((b) => b.title + (b.bookedFor ? `（${b.bookedFor}）` : "")).join("、");
  return (
    <button
      ref={box} title={cut ? titles : undefined}
      type="button" role="gridcell" className={first.owner === me ? "block mine" : "block"} style={{ gridColumn: `${from} / ${to}` }}
      data-id={first.id} data-start={cell.start} data-end={cell.end} aria-colindex={from} aria-colspan={to - from}
      aria-label={`${name} ${cell.start} 到 ${cell.end}，${titles}`} aria-haspopup="dialog" tabIndex={stop ? 0 : -1} onClick={() => onOpen(first.id)}
    >
      {titles}
    </button>
  );
}
