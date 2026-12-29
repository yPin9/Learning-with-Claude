// FLIP：先讓版面直接到位，再用 transform 把元素「放回舊位置」，最後放手讓它回到 0。
import { useLayoutEffect, useRef, type RefObject } from "react";

const calm = () => matchMedia("(prefers-reduced-motion: reduce)").matches; // JavaScript 的動畫不歸 CSS 媒體查詢管，要自己問

export function useFlip(list: RefObject<HTMLElement | null>): void {
  const before = useRef(new Map<Element, number>());
  useLayoutEffect(() => { // 外部系統是版面；要趕在繪製之前，否則會先閃一格新位置
    const now = new Map([...(list.current?.children ?? [])].map((el) => [el, (el as HTMLElement).offsetTop] as const)); // 一次讀完，再開始寫
    for (const [el, top] of now) {
      const old = before.current.get(el);
      if (old === undefined || old === top || calm()) continue;
      el.animate({ transform: [`translateY(${old - top}px)`, "none"] }, { duration: 400, easing: "ease-out" });
    }
    before.current = now;
  });
}
