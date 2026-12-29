// Suspense 的合約：資料還沒到，元件就把一個 Promise 交出去，等它有結果再從頭執行一次。
import { Suspense, use, useState } from "react";
import type { Booking } from "../../shared/domain.ts";
import { count } from "./log.ts";

const how = new URLSearchParams(location.search).get("how");
const load = (): Promise<Booking[]> => fetch("/api/bookings?date=2026-12-02").then((r) => r.json() as Promise<Booking[]>); // 實驗頁，後端是自己的

let kept: Promise<Booking[]> | undefined;
/** 同一份資料永遠交出同一個 Promise。 */
const cached = () => (kept ??= load());

/** 自己寫一個最小的 use：把狀態記在 Promise 身上，沒到就丟出去。只為了看懂，正式程式用 React 的 use。 */
type Tracked<T> = Promise<T> & { at?: "done" | "bad"; value?: T; why?: unknown };
function read<T>(p: Tracked<T>): T {
  if (p.at === "done") return p.value as T; // at 是 done 時一定寫過 value
  if (p.at === "bad") throw p.why;
  p.then((v) => { p.at = "done"; p.value = v; }, (e) => { p.at = "bad"; p.why = e; });
  throw p;
}
function Rows() {
  count("Rows 開始");
  const [mark] = useState(() => { count("初始值函式"); return 1; });
  const rows = how === "render" ? use(load()) : how === "mine" ? read(cached()) : use(cached());
  count("Rows 走完");
  return <ul data-mark={mark}>{rows.map((b) => <li key={b.id}>{b.title}</li>)}</ul>;
}
export const Contract = () => <Suspense fallback={<p id="wait">讀取中</p>}><Rows /></Suspense>;
