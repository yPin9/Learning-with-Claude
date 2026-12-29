import { memo } from "react";
import { useSelect } from "./BoardContext.tsx";
import { probe } from "./probe.ts";

// 三個 props 都是原始值，memo 比得出「沒變」。能不能用鍵盤操作留給 Ch 22。
export const Slot = memo(function Slot({ room, start, on }: { room: string; start: string; on: boolean }) {
  const select = useSelect();
  probe("Slot");
  return <div className={on ? "slot on" : "slot"} data-start={start} onClick={() => select({ room, start })} />;
});
