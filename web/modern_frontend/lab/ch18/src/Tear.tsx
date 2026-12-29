// 渲染到一半，外部的值變了。40 格，每格故意花 5 毫秒，用 Transition 掛上，讓它分段進行。
import { startTransition, useEffect, useLayoutEffect, useState } from "react";
import { createStore, useStore } from "../store/src/store.ts";
import { note } from "./log.ts";

const store = createStore({ version: 1 });
const slow = (ms: number) => { note("格"); const end = performance.now() + ms; while (performance.now() < end); };

function ByHand() {
  const [v, setV] = useState(() => store.get().version); // 常見的手寫訂閱
  useEffect(() => store.subscribe(() => setV(store.get().version)), []);
  slow(5);
  return <i>{v}</i>;
}
function ByHook() {
  const v = useStore(store, (s) => s.version);
  slow(5);
  return <i>{v}</i>;
}

export function Tear({ how }: { how: string }) {
  const [open, setOpen] = useState(false);
  const Cell = how === "hand" ? ByHand : ByHook;
  useLayoutEffect(() => {
    if (open) note(`第一次出現：${count()}`);
  }, [open]);
  return (
    <>
      <button type="button" onClick={() => { startTransition(() => setOpen(true)); setTimeout(() => store.set({ version: 2 }), 60); }}>打開</button>
      <p id="cells">{open && Array.from({ length: 40 }, (_, i) => <Cell key={i} />)}</p>
    </>
  );
}
/** 畫面上各個版本各有幾格。 */
function count(): string {
  const seen = Map.groupBy([...document.querySelectorAll("#cells i")], (el) => el.textContent);
  return [...seen].map(([v, els]) => `版本 ${v} 有 ${els.length} 格`).join("、");
}
