import { usePick } from "./BoardContext.tsx";
import { probe } from "./probe.ts";

// 原生 button：Tab 走得到、Enter 與空白鍵能用。72 個 Tab 停留點仍然太多，Ch 22 會改成方向鍵移動。
export function Slot({ room, start }: { room: string; start: string }) {
  const { selection, setSelection } = usePick();
  probe("Slot");
  const on = selection?.room === room && selection.start === start;
  return <button type="button" className={on ? "slot on" : "slot"} data-start={start} aria-label={`${room} ${start}`} aria-pressed={on} onClick={() => setSelection({ room, start })} />;
}
