import { useLayoutEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { addDays } from "../../shared/domain.ts";
import * as s from "./strategies.ts";

declare global {
  var __log: { date: string; rows: string; loading: boolean; error: string }[];
}
const HOW: Record<string, (date: string) => s.Shown> = {
  naive: s.useNaive, ignore: s.useIgnore, abort: s.useAbort, latest: s.useLatest, forward: s.useForward, debounce: s.useDebounce, finally: s.useFinally,
};
const useDay = HOW[new URLSearchParams(location.search).get("how") ?? "naive"] ?? s.useNaive; // 整頁只選一次，不會在渲染之間換 hook
globalThis.__log = [];

function Day() {
  const [date, setDate] = useState("2026-12-02");
  const { rows, loading, error } = useDay(date);
  const of = rows[0]?.date ?? "";
  // 量測用：每次提交記一筆畫面上的內容。
  useLayoutEffect(() => { globalThis.__log.push({ date, rows: of, loading, error }); });
  return (
    <>
      <button type="button" onClick={() => setDate((d) => addDays(d, 1))}>後一天</button>
      <h1>{date}</h1>
      <p id="rows" data-date={of}>{rows.map((b) => b.title).join("、")}</p>
      <p id="state">{error ? `失敗：${error}` : loading ? "讀取中" : "讀完了"}</p>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<Day />); // index.html 裡一定有 #root
