import type { Booking } from "../shared/domain.ts";

type Fields = Pick<Booking, "title" | "room" | "date" | "start" | "end">;
/** 一起才有意義的欄位綁成一組。只改開始時間，也算動了整個時段。 */
const GROUPS = { 主旨: ["title"], 時段: ["room", "date", "start", "end"] } as const;

/** base：我開始改的時候看到的。mine：我想要的。theirs：後端現在的。 */
export function merge(base: Fields, mine: Fields, theirs: Fields): { merged: Fields; clash: string[] } {
  const merged = { ...theirs }, clash: string[] = [];
  for (const [name, keys] of Object.entries(GROUPS)) {
    const same = (a: Fields, b: Fields) => keys.every((k) => a[k] === b[k]);
    if (same(mine, base)) continue; // 我沒動，用後端的
    if (!same(theirs, base) && !same(theirs, mine)) { clash.push(name); continue; } // 兩邊都動了，而且不一樣
    for (const k of keys) merged[k] = mine[k];
  }
  return { merged, clash };
}
