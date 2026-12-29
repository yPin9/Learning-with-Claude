// StrictMode 會把哪些函式多叫一次，以及它抓到的是什麼。
import { useEffect, useState } from "react";
import { note } from "./log.ts";

export function Lifecycle() {
  const [n, setN] = useState(() => { note("初始值函式"); return 0; });
  note("元件");
  useEffect(() => { note("effect 執行"); return () => note("effect 清理"); }, []);
  return <button type="button" onClick={() => { note("處理函式"); setN((x) => { note("更新函式"); return x + 1; }); }}>加一：{n}</button>;
}

const rooms = ["Taipei", "Tokyo"];

/** 故意寫錯：在渲染裡改了元件外面的陣列。 */
function Options() {
  rooms.push("（其他地點）");
  return <ul>{rooms.map((r, i) => <li key={i}>{r}</li>)}</ul>;
}
export function Impure() {
  const [n, setN] = useState(0);
  return <><button type="button" onClick={() => setN(n + 1)}>重畫</button><Options key="options" /></>;
}
