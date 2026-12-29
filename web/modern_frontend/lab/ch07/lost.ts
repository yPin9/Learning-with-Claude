// 窄化什麼時候會失效？三種情況，用 7.1 實測。
import type { Booking } from "../shared/domain.ts";
type Selection = { room: string; start: string };

// 一、閉包：函式晚一點才執行，那時變數可能已經換掉。
export function closure(initial: Selection | null): void {
  let selection = initial;
  if (selection === null) return;
  setTimeout(() => console.log(selection.room), 0); // 之後沒有再改：7.1 認得
}
export function closureReassigned(initial: Selection | null): void {
  let selection = initial;
  if (selection === null) return;
  setTimeout(() => console.log(selection.room), 0); // 錯 TS18047
  selection = null;
}

// 二、可變屬性：窄化的是「這條路徑」，不是那個物件。
type Board = { selection: Selection | null };
const board: Board = { selection: { room: "tokyo", start: "09:00" } };
const clear = (): void => { board.selection = null; };
export function property(): string {
  if (board.selection === null) return "沒有選取";
  clear();
  return board.selection.room; // 沒有錯誤，執行時會炸
}
export function propertyInCallback(b: Board): void {
  if (b.selection === null) return;
  setTimeout(() => console.log(b.selection.room), 0); // 錯 TS18047
  const { selection } = b;
  setTimeout(() => console.log(selection.room), 0); // 先存進 const 就好了
}

// 三、解構：拆開之後，兩個變數還記得彼此嗎？
type Load = { status: "ready"; data: Booking[] } | { status: "failed"; data: null };
export function destructured({ status, data }: Load): number {
  return status === "ready" ? data.length : 0; // 參數或 const 解構：記得
}
export function destructuredLet(load: Load): number {
  let { status, data } = load;
  if (status === "ready") return data.length; // 錯 TS18047
  status = "ready"; data = null;
  return 0;
}
export function separate(load: Load): number {
  const ready = load.status === "ready";
  return ready ? load.data.length : 0; // 條件先存進 const：記得
}

try { property(); } catch (e) { console.log(`property()：${(e as Error).message}`); }
