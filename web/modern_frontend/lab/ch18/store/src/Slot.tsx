import { memo } from "react";
import { useSetUi, useUi } from "./BoardContext.tsx";
import { probe } from "./probe.ts";

export const Slot = memo(function Slot({ room, start }: { room: string; start: string }) {
  const on = useUi((s) => s.selection?.room === room && s.selection.start === start); // 只訂閱一個布林值
  const set = useSetUi();
  probe("Slot");
  return <div className={on ? "slot on" : "slot"} data-start={start} onClick={() => set({ selection: { room, start } })} />;
});
