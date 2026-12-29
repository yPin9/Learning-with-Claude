// 甲組的前端：會議室清單。對外只有兩個約定：mount(el) 和 room:picked 事件。
import { useState } from "react";
import { createRoot } from "react-dom/client";

const ROOMS = ["Taipei", "Tokyo", "Seoul"];

export function Board({ extra }: { extra?: React.ReactNode }) {
  const [picked, setPicked] = useState("");
  const pick = (name: string) => {
    setPicked(name);
    window.dispatchEvent(new CustomEvent("room:picked", { detail: { name } }));
  };
  return (
    <section>
      {ROOMS.map((r) => <button key={r} type="button" aria-pressed={r === picked} onClick={() => pick(r)}>{r}</button>)}
      {extra}
    </section>
  );
}

export function mount(el: HTMLElement, extra?: React.ReactNode): void {
  createRoot(el).render(<Board extra={extra} />);
}
