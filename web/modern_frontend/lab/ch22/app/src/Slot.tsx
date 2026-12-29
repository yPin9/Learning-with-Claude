import { memo } from "react";
import { useSelect } from "./BoardContext.tsx";
import { column } from "./cells.ts";
import { probe } from "./probe.ts";

type Props = { room: string; name: string; start: string; end: string; on: boolean; stop: boolean };
/** 空的時段。用原生 button，Enter、空白鍵和點擊都會變成 click；role 改成 gridcell，說明它是格子裡的一格。 */
export const Slot = memo(function Slot({ room, name, start, end, on, stop }: Props) {
  const select = useSelect();
  probe("Slot");
  return (
    <button
      type="button" role="gridcell" className={on ? "slot on" : "slot"} style={{ gridColumn: column(start) }}
      data-start={start} data-end={end} aria-colindex={column(start)} aria-label={`${name} ${start}，空著`} aria-selected={on}
      tabIndex={stop ? 0 : -1} onClick={() => select({ room, start })}
    />
  );
});
