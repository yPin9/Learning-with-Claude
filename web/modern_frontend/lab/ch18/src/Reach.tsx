// context 的值變了，誰會跟著跑。中間那一層用 memo 包住，而且沒有任何 props。
import { createContext, memo, useContext, useState } from "react";
import { note } from "./log.ts";

type User = { name: string; theme: string };
const Plain = createContext("淺色");
const Whole = createContext<User>({ name: "", theme: "" });

const Middle = memo(function Middle() {
  note("中間層");
  return <><ReadPlain /><ReadName /></>;
});
function ReadPlain() {
  note("讀主題的");
  return <i>{useContext(Plain)}</i>;
}
function ReadName() {
  const { name } = useContext(Whole); // 只用到 name
  note("只用名字的");
  return <b>{name}</b>;
}

export function Reach() {
  const [plain, setPlain] = useState("淺色");
  const [user, setUser] = useState<User>({ name: "怡君", theme: "淺色" });
  const [, redraw] = useState(0);
  return (
    <>
      <button type="button" onClick={() => setPlain(plain === "淺色" ? "深色" : "淺色")}>主題字串換掉</button>
      <button type="button" onClick={() => setUser({ ...user, theme: "深色" })}>物件裡的主題換掉，名字沒變</button>
      <button type="button" onClick={() => redraw((n) => n + 1)}>Provider 重跑，值都沒變</button>
      <Plain value={plain}><Whole value={user}><Middle /></Whole></Plain>
    </>
  );
}
