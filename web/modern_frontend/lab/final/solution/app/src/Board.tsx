import { useLayoutEffect, useRef, useState, type FocusEvent, type KeyboardEvent } from "react";
import "./board.css";
import "./waiting.css";
import "./adjust.css";
import type { Booking } from "../../shared/domain.ts";
import { save, show, type Place, type Saved } from "./adjust.ts";
import { AdjustDialog } from "./AdjustDialog.tsx";
import { useData, useSearch, useSelection } from "./BoardContext.tsx";
import { column, covers } from "./cells.ts";
import { Details } from "./Details.tsx";
import { formatDate } from "./format.ts";
import { cellAt, destination, KEYS, VERTICAL } from "./navigate.ts";
import { probe } from "./probe.ts";
import { Row, SLOTS } from "./Row.tsx";
import { useDrag } from "./useDrag.ts";
import { useVisibleRooms } from "./useVisibleRooms.ts";

/** 存打開那一刻的樣子：調整要以使用者看到的那一版為準。tried 是拖曳沒成功時留下的位置與原因。 */
export type Opened = { booking: Booking; tried?: { to: Place; result: Saved } };

export function Board() {
  const { rooms, bookings, date, me, loading, failed, old, unreadable, reload, replace } = useData();
  const { query } = useSearch();
  const selection = useSelection();
  const visible = useVisibleRooms(rooms, query);
  probe("Board");

  const grid = useRef<HTMLDivElement>(null);
  const inside = useRef(false); // 焦點在不在格子裡
  const [active, setActive] = useState({ room: "", time: "08:00" });
  const [open, setOpen] = useState<Opened | null>(null);
  const [moved, setMoved] = useState<number | null>(null); // 只記是哪一筆。時段從清單算，之後又被別人移走時才不會說舊的
  // 停留點所在的那間被搜尋濾掉時，改用第一間。渲染時算，不另外存。
  const room = visible.some((r) => r.id === active.room) ? active.room : visible[0]?.id;
  const focusActive = () => { if (grid.current && room) cellAt(grid.current, room, active.time)?.focus(); };

  function focused(e: FocusEvent<HTMLElement>) {
    inside.current = true;
    const at = e.target.closest<HTMLElement>("[data-room]")?.dataset.room, time = e.target.dataset.start;
    if (at && time) setActive({ room: at, time });
  }
  function pressed(e: KeyboardEvent<HTMLElement>) {
    if (!KEYS.has(e.key) || e.altKey || e.metaKey || e.shiftKey) return; // Alt＋左是瀏覽器的上一頁，不要搶
    e.preventDefault(); // 到了邊緣也不要捲動整頁
    const to = destination(e.currentTarget, e.target as HTMLElement, e.key, e.ctrlKey, active.time); // 只有格子能拿到焦點，所以一定是 HTMLElement
    if (!to) return;
    to.focus(); // 觸發 focused()，停留點跟著焦點走
    const at = to.closest<HTMLElement>("[data-room]")?.dataset.room;
    if (at && VERTICAL.has(e.key)) setActive({ room: at, time: active.time }); // 上下移動時保留原本的時間
  }
  const drag = useDrag((id) => bookings.find((b) => b.id === id && b.owner === me), async (booking, to) => {
    setMoved(null);
    const result = await save(booking, to);
    if (result.is === "saved") saved(result.booking);
    else setOpen({ booking, tried: { to, result } }); // 沒成功才打開對話框，想要的位置還在裡面
  });
  function saved(b: Booking) {
    inside.current = true; // 那一格會在別的地方重畫，焦點要跟過去
    setActive({ room: b.room, time: b.start });
    setOpen(null);
    replace(b.id, b);
    setMoved(b.id);
  }
  const ghost = drag.ghost?.to, landed = bookings.find((b) => b.id === moved);
  // 瀏覽器會把焦點還給打開對話框的那一格。那一格如果已經不在了，就當作焦點還在格子裡，交給下面補。
  function closed() {
    inside.current = true;
    setOpen(null);
  }
  // 別人的預約進來，焦點所在的格子可能整個被換掉，瀏覽器會把焦點丟回 <body>。提交後、繪製前補回來。
  useLayoutEffect(() => {
    if (inside.current && document.activeElement === document.body) focusActive();
  });

  const pickedRoom = rooms.find((r) => r.id === selection?.room);
  // 選取是時段樣板，會跟著換日期（Ch 21）。新的一天那個時間可能已經有人訂了，格子上看不出來，要用文字說。
  const taken = selection && bookings.find((b) => b.room === selection.room && covers(b, selection.start));
  return (
    <div className="board">
      <div
        id="board" ref={grid} role="grid" aria-label={`${formatDate(date)} 的會議室時段`} aria-busy={loading} aria-describedby="board-help" aria-rowcount={visible.length + 1} aria-colcount={SLOTS.length + 1}
        onKeyDown={pressed} onFocus={focused} onBlur={() => { inside.current = false; }} {...drag.handlers}
      >
        <div className="row hours" role="row" aria-rowindex={1}>
          <span className="room" role="columnheader" aria-colindex={1}><span className="sr-only">會議室</span></span>
          {SLOTS.map((t) => <span key={t} role="columnheader" aria-colindex={column(t)}>{t.endsWith("00") && <span aria-hidden="true">{t.slice(0, 2)}</span>}<span className="sr-only">{t}</span></span>)}
        </div>
        {visible.map((r, i) => (
          <Row
            key={r.id} room={r} index={i + 2} onOpen={setOpen} ghostStart={ghost?.room === r.id ? ghost.start : undefined} ghostEnd={ghost?.room === r.id ? ghost.end : undefined}
            picked={selection?.room === r.id ? selection.start : null} at={r.id === room ? active.time : null}
          />
        ))}
      </div>
      <p id="board-help">用鍵盤：方向鍵移動，Enter 選時段或打開預約，Tab 到表單。藍色是你訂的：打開就能改時段，用滑鼠也可以直接拖。</p>
      <output id="board-state">
        {loading && `正在讀 ${formatDate(date)} 的預約…`}
        {failed && <>讀不到 {formatDate(date)} 的預約，所以不知道哪裡空著。<button type="button" onClick={reload}>再試一次</button></>}
        {unreadable > 0 && `有 ${unreadable} 筆預約的資料看不懂，沒有畫出來。訂之前請先問行政。`}
        {old && <>剛才沒有更新成功，這可能不是最新的。<button type="button" onClick={reload}>再試一次</button></>}
      </output>
      <output id="moved-to">{drag.ghost?.dropped ? "正在改時段…" : landed && `「${landed.title}」現在是 ${rooms.find((r) => r.id === landed.room)?.name} ${show(landed)}`}</output>
      {/* 這三個朗讀區域各管一件事。焦點走到哪裡由報讀軟體自己唸，不在這裡重複。 */}
      <output id="found">{query.trim() ? `${visible.length} 間符合` : ""}</output>
      <output className="sr-only">{formatDate(date)}</output>
      <output className={taken ? "" : "sr-only"} id="picked">
        {selection && pickedRoom && (taken ? `${pickedRoom.name} ${selection.start} 這一天${taken.owner === me ? "你已經訂了" : "已經有人訂了"}` : `已帶入表單：${pickedRoom.name} ${selection.start}`)}
      </output>
      {open && (open.booking.owner === me
        ? <AdjustDialog {...open} rooms={rooms} onSaved={saved} onClose={closed} />
        : <Details booking={bookings.find((b) => b.id === open.booking.id)} rooms={rooms} onClose={closed} />)}
    </div>
  );
}
