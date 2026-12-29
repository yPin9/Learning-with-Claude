import { useLayoutEffect, useRef, useState, type FocusEvent, type KeyboardEvent } from "react";
import "./board.css";
import { useData, useSearch, useSelection } from "./BoardContext.tsx";
import { column, covers } from "./cells.ts";
import { Details } from "./Details.tsx";
import { formatDate } from "./format.ts";
import { cellAt, destination, KEYS, VERTICAL } from "./navigate.ts";
import { probe } from "./probe.ts";
import { Row, SLOTS } from "./Row.tsx";
import { useVisibleRooms } from "./useVisibleRooms.ts";
import { useWindow } from "./useWindow.ts";

const ROW = 45; // 一列的高度：44 加底線。改 CSS 時要一起改

export function Board() {
  const { rooms, bookings, date, me } = useData();
  const { query } = useSearch();
  const selection = useSelection();
  const visible = useVisibleRooms(rooms, query);
  probe("Board");

  const grid = useRef<HTMLDivElement>(null);
  const inside = useRef(false); // 焦點在不在格子裡
  const [active, setActive] = useState({ room: "", time: "08:00" });
  const [open, setOpen] = useState<number | null>(null); // 存 id，內容去清單裡查
  // 停留點所在的那間被搜尋濾掉時，改用第一間。渲染時算，不另外存。
  const room = visible.some((r) => r.id === active.room) ? active.room : visible[0]?.id;
  const list = useWindow({ count: visible.length, size: ROW, near: visible.findIndex((r) => r.id === room) });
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
        id="board" ref={grid} role="grid" aria-label={`${formatDate(date)} 的會議室時段`} aria-describedby="board-help" aria-rowcount={visible.length + 1} aria-colcount={SLOTS.length + 1}
        onKeyDown={pressed} onFocus={focused} onBlur={() => { inside.current = false; }}
      >
        <div className="row hours" role="row" aria-rowindex={1}>
          <span className="room" role="columnheader" aria-colindex={1}><span className="sr-only">會議室</span></span>
          {SLOTS.map((t) => <span key={t} role="columnheader" aria-colindex={column(t)}>{t.endsWith("00") && <span aria-hidden="true">{t.slice(0, 2)}</span>}<span className="sr-only">{t}</span></span>)}
        </div>
        <div role="rowgroup" ref={list.box} style={{ paddingBottom: list.after }}>
          {list.items.map(({ index, gap }) => {
            const r = visible[index]!; // useWindow 只給 0 到 count - 1
            return (
              <div key={r.id} role="none" style={{ marginTop: gap }}>
                <Row
                  room={r} index={index + 2} onOpen={setOpen}
                  picked={selection?.room === r.id ? selection.start : null} at={r.id === room ? active.time : null}
                />
              </div>
            );
          })}
        </div>
      </div>
      <p id="board-help">用鍵盤：方向鍵移動，Enter 選時段或看預約內容，Tab 到表單。</p>
      {/* 三個朗讀區域各管一件事。焦點走到哪裡由報讀軟體自己唸，不在這裡重複。 */}
      <output id="found">{query.trim() ? `${visible.length} 間符合` : ""}</output>
      <output className="sr-only">{formatDate(date)}</output>
      <output className={taken ? "" : "sr-only"} id="picked">
        {selection && pickedRoom && (taken ? `${pickedRoom.name} ${selection.start} 這一天${taken.owner === me ? "你已經訂了" : "已經有人訂了"}` : `已帶入表單：${pickedRoom.name} ${selection.start}`)}
      </output>
      {open !== null && (
        <Details booking={bookings.find((b) => b.id === open)} rooms={rooms} onClose={closed} />
      )}
    </div>
  );
}
