import { useBoard } from "./BoardContext.tsx";
import { probe } from "./probe.ts";

export function Slot({ room, start }: { room: string; start: string }) {
  const { selection, setSelection } = useBoard();
  probe("Slot");
  const on = selection?.room === room && selection.start === start;
  return <div className={on ? "slot on" : "slot"} data-start={start} onClick={() => setSelection({ room, start })} />;
}
