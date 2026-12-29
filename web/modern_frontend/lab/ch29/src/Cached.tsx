// 失敗的 Promise 留在快取裡，再試幾次都是同一個失敗。
import { Suspense, use, useState } from "react";
import { ErrorBoundary } from "./ErrorBoundary.tsx";

let asked = 0;
const ask = () => { asked++; return asked === 1 ? Promise.reject(new Error("連不上")) : Promise.resolve("週會"); }; // 第二次就會成功
let cache: Promise<string> | undefined;
const read = () => (cache ??= ask());
const Title = () => <p className="title">{use(read())}</p>;

export function Cached() {
  const [clear, setClear] = useState(false);
  return (
    <>
      <label><input type="checkbox" checked={clear} onChange={(e) => setClear(e.target.checked)} />重試時丟掉快取</label>
      <ErrorBoundary name="標題" onRetry={() => { if (clear) cache = undefined; }}>
        <Suspense fallback={<p>讀取中…</p>}><Title /></Suspense>
      </ErrorBoundary>
    </>
  );
}
