// 量測用的進入點：包一層 <Profiler>，並接上 INP 的歸因資料。正式版 React 不會呼叫 onRender。
import { Profiler } from "react";
import { createRoot } from "react-dom/client";
import { onINP } from "web-vitals/attribution";
import { App } from "./App.tsx";
import type {} from "./seen.ts"; // __seen 的型別
import "./style.css";

globalThis.__seen = { commits: [], inp: [] };
onINP(({ value, attribution: a }) => {
  __seen.inp.push({ value, target: a.interactionTarget ?? "", delay: a.inputDelay, handling: a.processingDuration, painting: a.presentationDelay });
}, { reportAllChanges: true, durationThreshold: 16 });

createRoot(document.getElementById("root")!).render(
  <Profiler id="app" onRender={(_id, phase, actual, base) => { __seen.commits.push({ phase, actual, base }); }}>
    <App />
  </Profiler>,
);
