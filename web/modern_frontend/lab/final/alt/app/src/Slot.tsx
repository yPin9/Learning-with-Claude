import { OPEN, SLOT, toMinutes } from "../../shared/domain.ts";
import { usePick } from "./BoardContext.tsx";
import { probe } from "./probe.ts";

export function Slot({ room, start }: { room: string; start: string }) {
  const { selection, setSelection } = usePick();
  probe("Slot");
  const on = selection?.room === room && selection.start === start;
  return (
    <button
      type="button" className={on ? "slot on" : "slot"} data-start={start} aria-label={`${room} ${start}`} aria-pressed={on}
      style={{ gridColumn: (toMinutes(start) - OPEN) / SLOT + 2 }} // 不寫的話，預約佔住的格子會把後面整排往右推
      onClick={() => setSelection({ room, start })}
    />
  );
}
