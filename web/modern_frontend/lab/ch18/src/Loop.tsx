// selector 每次都回傳新物件，會發生什麼事；以及三種改法。
import { useShallow } from "zustand/react/shallow";
import { createStore as createZustand, useStore as useZustand } from "zustand";
import { createStore, useStore } from "../store/src/store.ts";
import { note } from "./log.ts";

const initial = { query: "to", rooms: ["Taipei", "Tokyo", "Seoul"], clicks: 0 };
const mine = createStore(initial);
const theirs = createZustand(() => initial);

function Bad() {
  note("執行");
  return <b>{useStore(mine, (s) => ({ query: s.query })).query}</b>;
}
function BadZustand() {
  note("執行");
  return <b>{useZustand(theirs, (s) => ({ query: s.query })).query}</b>;
}
function Good() {
  note("執行");
  const query = useStore(mine, (s) => s.query), rooms = useStore(mine, (s) => s.rooms); // 挑原本就在的東西
  return <b>{rooms.filter((r) => r.toLowerCase().includes(query)).join("、")}</b>; // 在渲染時才算
}
function Shallow() {
  note("執行");
  return <b>{useZustand(theirs, useShallow((s) => ({ query: s.query }))).query}</b>; // 逐欄比較，相同就沿用上一個物件
}

export function Loop({ how }: { how: string }) {
  const Page = { bad: Bad, zustand: BadZustand, shallow: Shallow }[how] ?? Good;
  return (
    <>
      <button type="button" onClick={() => { mine.set({ clicks: mine.get().clicks + 1 }); theirs.setState((s) => ({ clicks: s.clicks + 1 })); }}>改不相干的欄位</button>
      <Page />
    </>
  );
}
