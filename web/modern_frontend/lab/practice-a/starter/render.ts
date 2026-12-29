// 純函式：同樣的 state 永遠得到同樣的結果，不碰 document、不改 state。
import type { State } from "./state.ts";

export function render(state: State): string {
  return `還沒寫：${state.date}`;
}
