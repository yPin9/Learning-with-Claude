import { useEffect, useEffectEvent, useLayoutEffect, useRef, useState, type RefObject } from "react";
import { flushSync } from "react-dom";

const SPARE = 5; // 畫面上下各多準備幾列：捲動時不露白，PageUp／PageDown 一次也剛好跳 5 列

export type Item = { index: number; gap: number }; // gap：這一列前面空了多少像素，由沒有建立的列留下
type Range = { first: number; last: number };
type Options = { count: number; size: number; near: number };

/**
 * 固定列高的虛擬清單，跟著整頁捲動。只決定「要建立哪幾列」，長什麼樣子由呼叫的人決定。
 * near：鍵盤停留點在第幾列。它附近的列就算捲到畫面外也要留著，否則焦點會掉到 <body>。
 */
export function useWindow({ count, size, near }: Options): { box: RefObject<HTMLDivElement | null>; items: Item[]; after: number } {
  const box = useRef<HTMLDivElement>(null);
  const [seen, setSeen] = useState<Range>({ first: 0, last: 0 }); // 畫面裝得下第幾列到第幾列，last 不含，可能超過總數

  const look = () => { // 不用總數去切：篩選只讓總數變少時，範圍沒變，就不必重跑
    const top = box.current?.getBoundingClientRect().top ?? 0;
    return { first: Math.max(Math.floor(-top / size), 0), last: Math.ceil((innerHeight - top) / size) };
  };
  const scrolled = useEffectEvent(() => { const now = look(); setSeen((old) => (same(old, now) ? old : now)); });
  // 剛提交完就 setState，值相同也會多跑一次元件（Ch 15），所以這裡先比再設。
  const committed = useEffectEvent(() => { const now = look(); if (!same(seen, now)) setSeen(now); });
  const everything = useEffectEvent(() => flushSync(() => setSeen({ first: 0, last: count }))); // 列印要在事件結束前就畫好

  // oxlint-disable-next-line react/set-state-in-effect -- 量版面就是要等 DOM 改好，這是 useLayoutEffect 的用途
  useLayoutEffect(() => committed(), [count]); // 繪製前先量，第一格畫面就是對的
  useEffect(() => {
    const move = () => scrolled(), all = () => everything();
    addEventListener("scroll", move, { passive: true });
    addEventListener("resize", move);
    addEventListener("beforeprint", all);
    addEventListener("afterprint", move);
    return () => {
      removeEventListener("scroll", move);
      removeEventListener("resize", move);
      removeEventListener("beforeprint", all);
      removeEventListener("afterprint", move);
    };
  }, []);

  const wanted = new Set([0, count - 1]); // 頭尾永遠在，Ctrl+Home／Ctrl+End 才找得到
  for (let i = seen.first - SPARE; i < seen.last + SPARE; i++) wanted.add(i);
  for (let i = near - SPARE; i <= near + SPARE; i++) wanted.add(i);

  const items: Item[] = [];
  let next = 0; // 上一列的下一個位置
  for (const index of [...wanted].filter((i) => i >= 0 && i < count).sort((a, b) => a - b)) {
    items.push({ index, gap: (index - next) * size });
    next = index + 1;
  }
  return { box, items, after: (count - next) * size };
}
const same = (a: Range, b: Range) => a.first === b.first && a.last === b.last;
