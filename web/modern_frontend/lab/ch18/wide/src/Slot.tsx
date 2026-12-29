// 對照用：context 拆好了，但每一格都自己讀「目前選了哪一格」。疊在 ch18/app 上面用。
import { memo } from "react";
import { useSelect, useSelection } from "./BoardContext.tsx";
import { probe } from "./probe.ts";

export const Slot = memo(function Slot({ room, start }: { room: string; start: string; on: boolean }) {
  const selection = useSelection(), select = useSelect();
  probe("Slot");
  const on = selection?.room === room && selection.start === start;
  return <div className={on ? "slot on" : "slot"} data-start={start} onClick={() => select({ room, start })} />;
});
