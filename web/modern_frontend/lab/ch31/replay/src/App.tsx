import { Suspense, use, useState } from "react";

declare global { var __log: string[]; }
const log = (s: string) => { globalThis.__log.push(s); };

/** 測試腳本決定「這一塊的程式」什麼時候到；伺服器端沒有這道門。 */
export const gate = Promise.withResolvers<void>();

export function App() {
  return (
    <html lang="zh-Hant-TW">
      <head><meta charSet="utf-8" /><title>早到的操作</title></head>
      <body>
        <Suspense fallback={<p>讀取中</p>}><Panel /></Suspense>
      </body>
    </html>
  );
}

function Panel() {
  if (typeof window !== "undefined") use(gate.promise);
  const [query, setQuery] = useState("");
  const [n, setN] = useState(0);
  return (
    <section>
      <button id="click" type="button" onClick={() => { log("click"); setN(n + 1); }}>按 {n}</button>
      <input id="type" value={query} onKeyDown={() => log("keydown")} onChange={(e) => { log("change"); setQuery(e.target.value); }} />
      <p>state：<b id="state">{query}</b></p>
      <p id="hover" onMouseEnter={() => log("mouseenter")}>滑過這裡</p>
      <input id="focus" onFocus={() => log("focus")} />
      <form id="handler" onSubmit={(e) => { e.preventDefault(); log("submit"); }}><button>送出（onSubmit）</button></form>
      <form id="action" action={(f: FormData) => log(`action ${f.get("title")}`)}><input name="title" /><button>送出（action）</button></form>
    </section>
  );
}
