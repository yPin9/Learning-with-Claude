// 設完 state 馬上讀 DOM，讀到的是舊的。三種寫法各加一筆，再捲到最後一筆。
import { useLayoutEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";

export function Scroll() {
  const [rows, setRows] = useState(["週會", "客戶簡報", "設計評審", "一對一", "專案週報"]);
  const [follow, setFollow] = useState(0);
  const list = useRef<HTMLUListElement>(null);
  const add = (title: string) => setRows((old) => [...old, title]);
  const toEnd = () => list.current?.lastElementChild?.scrollIntoView({ block: "nearest" });
  useLayoutEffect(() => { if (follow) toEnd(); }, [follow]);
  return (
    <>
      <button type="button" onClick={() => { add("面談"); toEnd(); }}>直接捲</button>
      <button type="button" onClick={() => { flushSync(() => add("面談")); toEnd(); }}>先 flushSync</button>
      <button type="button" onClick={() => { add("面談"); setFollow((n) => n + 1); }}>用 layout effect</button>
      <ul ref={list} className="list">{rows.map((r, i) => <li key={i}>{r}</li>)}</ul>
    </>
  );
}
