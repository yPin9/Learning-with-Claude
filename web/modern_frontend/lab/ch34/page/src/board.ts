import { items } from "./dom.ts";
import { label as clock } from "./hours.ts";
import { count, pick } from "./picked.ts";
import { ROOMS, type Room } from "./rooms.ts";

// 和 hours.ts 的 label 同名，各自在自己的檔案裡，本來互不相干。
function label(room: Room): string {
  return `${room.name}：${clock(room.free)} 起有空`;
}

export function render(): void {
  document.querySelector("#count")!.textContent = `想訂 ${count} 間`;
  items("#list", ROOMS.map(label), () => { pick(); render(); });
}
