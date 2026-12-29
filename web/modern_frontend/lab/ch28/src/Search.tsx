// 60 間會議室，每一列故意花 1 毫秒。打字時，四種更新清單的方式。
import { memo, useDeferredValue, useLayoutEffect, useState, useTransition } from "react";
import { burn, count, note } from "./log.ts";

const ROOMS = Array.from({ length: 60 }, (_, i) => `Room ${String(i + 1).padStart(2, "0")}`);
const how = new URLSearchParams(location.search).get("how");

function Row({ name }: { name: string }) {
  count("Row");
  burn(1);
  return <li>{name}</li>;
}
function List({ query }: { query: string }) {
  count("List 開始");
  useLayoutEffect(() => { count("List 提交"); note(query); });
  return <ul>{ROOMS.filter((r) => r.toLowerCase().includes(query.toLowerCase())).map((r) => <Row key={r} name={r} />)}</ul>;
}
const MemoList = memo(List);

function Direct() {
  const [text, setText] = useState("");
  return <><input value={text} onChange={(e) => setText(e.target.value)} /><MemoList query={text} /></>;
}
function Deferred({ list: L }: { list: typeof List }) {
  const [text, setText] = useState(""), later = useDeferredValue(text);
  return <><input value={text} onChange={(e) => setText(e.target.value)} /><p id="busy">{text === later ? "" : "更新中"}</p><L query={later} /></>;
}
function Transition() {
  const [text, setText] = useState(""), [query, setQuery] = useState(""), [pending, start] = useTransition();
  return (
    <>
      <input value={text} onChange={(e) => { const v = e.target.value; setText(v); start(() => setQuery(v)); }} />
      <p id="busy">{pending ? "更新中" : ""}</p>
      <MemoList query={query} />
    </>
  );
}
export const Search = () => how === "deferred" ? <Deferred list={MemoList as typeof List} /> : how === "nomemo" ? <Deferred list={List} /> : how === "transition" ? <Transition /> : <Direct />; // memo 之後仍是同一組 props
