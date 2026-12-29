// 選一段時間：第一下是起點，第二下是終點。規則是純函式，外觀完全交給使用的人。
import { useState } from "react";

export type Range = { from: string; to: string | null } | null;

export function next(range: Range, time: string): Range {
  if (!range || range.to !== null) return { from: time, to: null }; // 沒有選過，或上一段已經選完：重新開始
  return time < range.from ? { from: time, to: range.from } : { from: range.from, to: time }; // 往回點也可以
}
export const inside = (range: Range, time: string) => range !== null && time >= range.from && time <= (range.to ?? range.from);

export function useRange() {
  const [range, setRange] = useState<Range>(null);
  return {
    range,
    clear: () => setRange(null),
    /** 展開到任何可以按的元素上。 */
    itemProps: (time: string) => ({ "aria-pressed": inside(range, time), onClick: () => setRange((r) => next(r, time)) }),
  };
}
