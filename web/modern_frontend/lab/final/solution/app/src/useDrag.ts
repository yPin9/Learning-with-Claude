import { useEffect, useRef, useState, type MouseEvent, type PointerEvent } from "react";
import type { Booking } from "../../shared/domain.ts";
import { same, shift, type Place } from "./adjust.ts";

/** to 是 null 代表指標不在任何一間會議室上，放開等於取消。 */
export type Ghost = { booking: Booking; to: Place | null; dropped: boolean };
type Grab = { booking: Booking; x: number; y: number; slot: number; moving: boolean };
const FAR = 6; // 手會抖。移動超過幾個像素才算拖曳，否則是點擊

/** 用指標把自己的預約拖到別的位置。事件掛在整塊板子上，拖到一半那一列重畫也不會中斷。 */
export function useDrag(mine: (id: number) => Booking | undefined, drop: (b: Booking, to: Place) => Promise<void>) {
  const [ghost, setGhost] = useState<Ghost | null>(null);
  const grab = useRef<Grab>(null), dragged = useRef(false);
  const stop = () => { grab.current = null; setGhost((g) => (g?.dropped ? g : null)); };

  const dragging = ghost !== null && !ghost.dropped;
  useEffect(() => { // 焦點不一定在板子裡（Safari 點按鈕不會移焦點），所以聽整個文件
    if (!dragging) return;
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") stop(); };
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [dragging]);

  function onPointerDown(e: PointerEvent<HTMLElement>) {
    dragged.current = false;
    const block = (e.target as Element).closest<HTMLElement>("[data-adjust]"); // 事件來自元素，不會是文字節點
    const booking = block && mine(Number(block.dataset.adjust));
    if (!booking || e.button !== 0 || e.pointerType === "touch" || ghost) return; // 手指留給捲動，點一下開對話框
    grab.current = { booking, x: e.clientX, y: e.clientY, slot: block.getBoundingClientRect().width / Number(block.ariaColSpan), moving: false };
  }
  function onPointerMove(e: PointerEvent<HTMLElement>) {
    const g = grab.current;
    if (!g || (!g.moving && Math.hypot(e.clientX - g.x, e.clientY - g.y) < FAR)) return;
    if (!g.moving) { g.moving = dragged.current = true; e.currentTarget.setPointerCapture(e.pointerId); }
    const over = document.elementFromPoint(e.clientX, e.clientY)?.closest<HTMLElement>("[data-room]");
    const room = over && e.currentTarget.contains(over) ? over.dataset.room : undefined;
    const to = room === undefined ? null : shift(g.booking, room, Math.round((e.clientX - g.x) / g.slot));
    // 還在同一格就不更新，指標動一個像素不必重畫一次
    setGhost((now) => (now && (now.to && to ? same(now.to, to) : now.to === to) ? now : { booking: g.booking, to, dropped: false }));
  }
  function onPointerUp() {
    const g = ghost;
    if (!grab.current?.moving || !g?.to || same(g.to, g.booking)) return stop();
    grab.current = null;
    setGhost({ ...g, dropped: true });
    void drop(g.booking, g.to).finally(() => setGhost(null)); // 有結果之前，影子留在新的位置
  }
  return {
    ghost,
    handlers: {
      onPointerDown, onPointerMove, onPointerUp, onPointerCancel: stop,
      // 放開之後瀏覽器可能再送一次 click，那不是要打開對話框
      onClickCapture: (e: MouseEvent) => { if (dragged.current) { dragged.current = false; e.stopPropagation(); } },
    },
  };
}
