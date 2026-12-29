import { Suspense, useEffect } from "react";

declare global { var __log: string[]; }
const log = (s: string) => { globalThis.__log?.push(s); };
const busy = (ms: number) => { if (typeof window === "undefined") return; const t = performance.now(); while (performance.now() - t < ms); };

export function App() {
  return (
    <html lang="zh-Hant-TW">
      <head><meta charSet="utf-8" /><title>選擇性水合</title></head>
      <body>{["甲", "乙", "丙"].map((name) => <Suspense key={name} fallback={null}><Block name={name} /></Suspense>)}</body>
    </html>
  );
}

/** 60 列，每列假裝要算 5 毫秒，所以一塊約 0.3 秒，中途會讓出主執行緒。 */
function Block({ name }: { name: string }) {
  useEffect(() => log(`${name} 可以操作`), [name]);
  return (
    <section>
      <button id={name} type="button" onClick={() => log(`${name} 收到點擊`)}>{name}</button>
      {Array.from({ length: 60 }, (_, i) => <Item key={i} />)}
    </section>
  );
}
function Item() { busy(5); return <i>．</i>; }
