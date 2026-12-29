import { startTransition } from "react";

/** 同一個更新，三種身分：點擊當下、計時器裡、包在 Transition 裡。 */
export function update(mode: string, change: () => void): void {
  if (mode === "transition") startTransition(change);
  else if (mode === "timer") setTimeout(change);
  else change();
}
