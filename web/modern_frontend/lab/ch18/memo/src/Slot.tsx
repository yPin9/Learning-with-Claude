import { memo } from "react";
import { useBoard } from "./BoardContext.tsx";
import { probe } from "./probe.ts";

export const Slot = memo(function Slot({ room, start }: { room: string; start: string }) {
  const { selection, setSelection } = useBoard(); // 從 context 讀，memo 擋不住
  probe("Slot");
  const on = selection?.room === room && selection.start === start;
  return <div className={on ? "slot on" : "slot"} data-start={start} onClick={() => setSelection({ room, start })} />;
});
