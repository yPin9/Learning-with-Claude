import { startTransition, useRef, useState, ViewTransition } from "react";
import { createRoot } from "react-dom/client";
import { useFlip } from "./useFlip.ts";
import "./page.css";

type Item = { id: number; title: string; start: string };
const ITEMS: Item[] = [
  { id: 6, title: "供應商來訪", start: "16:30" },
  { id: 2, title: "客戶簡報", start: "14:00" },
  { id: 1, title: "週會", start: "10:00" },
];
const how = new URLSearchParams(location.search).get("how") ?? "css";

function List() {
  const [items, setItems] = useState(ITEMS), ref = useRef<HTMLUListElement>(null), off = useRef(null);
  useFlip(how === "flip" ? ref : off);
  const update = (next: Item[]) => (how === "view" ? startTransition(() => setItems(next)) : setItems(next));
  return (
    <>
      <button type="button" onClick={() => update(items.toSorted((a, b) => a.start.localeCompare(b.start)))}>依時間排</button>
      <button type="button" onClick={() => update([...items, { id: 9, title: "面試", start: "17:00" }])}>新增</button>
      <button type="button" onClick={() => update(items.filter((x) => x.id !== 2))}>取消客戶簡報</button>
      <ul ref={ref}>
        {items.map((x) => {
          const li = <li key={x.id} id={`i${x.id}`}>{x.start} {x.title}</li>;
          return how === "view" ? <ViewTransition key={x.id}>{li}</ViewTransition> : li;
        })}
      </ul>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<List />); // index.html 裡一定有 #root
