// 誰跟著渲染、誰可以跳過。每顆按鈕是一種更新，腳本數每個元件執行幾次。
import { memo, useState, type ReactNode } from "react";
import { note } from "./log.ts";

function Child({ name }: { name: string }) {
  note(name);
  return <i>{name}</i>;
}
const MemoChild = memo(function MemoChild({ name }: { name: string; style?: object }) {
  note(name);
  return <i>{name}</i>;
});

function Own() {
  const [n, setN] = useState(0);
  note("自己有 state 的孩子");
  return <button type="button" onClick={() => setN(n + 1)}>孩子更新自己</button>;
}

/** state 放在外殼裡，內容由外面傳進來。 */
function Shell({ children }: { children: ReactNode }) {
  const [n, setN] = useState(0);
  note("外殼");
  return <div><button type="button" onClick={() => setN(n + 1)}>外殼更新</button>{children}</div>;
}

export function Bail() {
  const [n, setN] = useState(0);
  const [rooms, setRooms] = useState(["Taipei", "Tokyo"]);
  note("父元件");
  return (
    <>
      <button type="button" onClick={() => setN(0)}>設成 0</button>
      <button type="button" onClick={() => setN(1)}>設成 1</button>
      <button type="button" onClick={() => { rooms.push("Seoul"); setRooms(rooms); }}>就地 push</button>
      <button type="button" onClick={() => setRooms([...rooms])}>內容相同的新陣列</button>
      <output>{n}：{rooms.join("、")}</output>
      <Child name="普通孩子" />
      <MemoChild name="memo 孩子" />
      <MemoChild name="memo 孩子（每次新物件）" style={{ color: "red" }} />
      <Own />
      <Shell><Child name="外殼的內容" /></Shell>
    </>
  );
}
