// 對照用：每一格換成原生 button，其他都不動。疊在 ch18/app 上面用。
import { memo } from "react";
import { useSelect } from "./BoardContext.tsx";
import { probe } from "./probe.ts";

export const Slot = memo(function Slot({ room, start, on }: { room: string; start: string; on: boolean }) {
  const select = useSelect();
  probe("Slot");
  return <button type="button" className={on ? "slot on" : "slot"} data-start={start} aria-label={`${room} ${start}`} aria-pressed={on} onClick={() => select({ room, start })} />;
});
