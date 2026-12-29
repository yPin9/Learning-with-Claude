// 什麼時候渲染：同一個動作裡設好幾次 state，React 渲染幾次、在哪一刻渲染。
import { useLayoutEffect, useState } from "react";
import { flushSync } from "react-dom";
import { note } from "./log.ts";

const pause = () => new Promise((r) => setTimeout(r, 10));

function Badge() {
  const [n, setN] = useState(0);
  note(`渲染 Badge ${n}`);
  return <button type="button" onClick={() => setN((x) => x + 1)}>徽章 {n}</button>;
}

export function Batch() {
  const [n, setN] = useState(0);
  const [title, setTitle] = useState("無");
  note(`渲染 n=${n} ${title}`);
  useLayoutEffect(() => { note("提交"); });

  const actions: Record<string, () => void> = {
    "值 ×3": () => { setN(n + 1); setN(n + 1); setN(n + 1); note(`處理函式結束，手上的 n=${n}`); },
    "函式 ×3": () => { setN((x) => x + 1); setN((x) => x + 1); setN((x) => x + 1); note(`處理函式結束，手上的 n=${n}`); },
    "兩個 state": () => { setN((x) => x + 1); setTitle("週會"); note("處理函式結束"); },
    "await 前後": async () => {
      setN((x) => x + 1); setTitle("儲存中");
      await pause();
      note("await 回來");
      setN((x) => x + 1); setTitle("已儲存");
      note(`處理函式結束，手上的 n=${n}`);
    },
    "flushSync ×3": () => {
      for (let i = 0; i < 3; i++) flushSync(() => setN((x) => x + 1));
      note(`處理函式結束，手上的 n=${n}`);
    },
    "排在微任務": () => {
      queueMicrotask(() => note("先登記的微任務"));
      setN((x) => x + 1);
      queueMicrotask(() => note("後登記的微任務"));
      note("處理函式結束");
    },
    "練習 1": async () => { setN(n + 1); await pause(); setN(n + 1); },
  };
  return (
    // oxlint-disable-next-line jsx-a11y/click-events-have-key-events, jsx-a11y/no-noninteractive-element-interactions -- 只用來看冒泡的順序
    <p onClick={() => note("冒泡到外層")}>
      <output>{n} {title}</output>
      {Object.entries(actions).map(([name, run]) => <button key={name} type="button" onClick={run}>{name}</button>)}
      <Badge />
    </p>
  );
}
