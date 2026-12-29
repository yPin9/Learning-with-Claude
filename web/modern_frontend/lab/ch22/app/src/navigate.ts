// 方向鍵要去哪一格。只讀 DOM，不改任何東西；沒有地方可去就回傳 undefined。
import { covers } from "./cells.ts";

const PAGE = 5; // PageUp／PageDown 一次跳幾間
const row = (el: Element | undefined) => [...(el?.querySelectorAll<HTMLElement>('[role="gridcell"]') ?? [])];
const at = (el: Element | undefined, time: string) => row(el).find((c) => covers({ start: c.dataset.start ?? "", end: c.dataset.end ?? "" }, time));

export function cellAt(grid: Element, room: string, time: string): HTMLElement | undefined {
  return at(grid.querySelector(`[data-room="${CSS.escape(room)}"]`) ?? undefined, time);
}
/** time：使用者目前停在哪個時間。穿過很寬的預約時，上下移動要回到原本那一欄。 */
export function destination(grid: Element, from: HTMLElement, key: string, ctrl: boolean, time: string): HTMLElement | undefined {
  const rows = [...grid.querySelectorAll("[data-room]")], y = rows.findIndex((r) => r.contains(from));
  const here = row(rows[y]), x = here.indexOf(from);
  if (y < 0 || x < 0) return undefined;
  switch (key) {
    case "ArrowRight": return here[x + 1];
    case "ArrowLeft": return here[x - 1];
    case "ArrowDown": return at(rows[y + 1], time);
    case "ArrowUp": return at(rows[y - 1], time);
    case "PageDown": return at(rows[Math.min(y + PAGE, rows.length - 1)], time);
    case "PageUp": return at(rows[Math.max(y - PAGE, 0)], time);
    case "Home": return ctrl ? row(rows[0])[0] : here[0];
    case "End": return ctrl ? row(rows.at(-1)).at(-1) : here.at(-1);
  }
  return undefined;
}
export const VERTICAL = new Set(["ArrowDown", "ArrowUp", "PageDown", "PageUp"]);
export const KEYS = new Set([...VERTICAL, "ArrowLeft", "ArrowRight", "Home", "End"]);
