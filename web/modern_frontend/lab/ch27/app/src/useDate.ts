import { useCallback, useEffect, useState } from "react";
import { formatDate } from "./format.ts";

const TODAY = "2026-12-02"; // 案例的「今天」固定，和假後端一致

/** 網址是任何人都能改的外部輸入：格式對，而且真的有這一天，才採用。 */
export function dateFrom(search: string): string {
  const d = new URLSearchParams(search).get("date") ?? "";
  const ms = /^\d{4}-\d{2}-\d{2}$/.test(d) ? Date.parse(d) : NaN;
  // Date.parse 會把 2 月 30 日算成 3 月 2 日。轉回字串還是同一天，才代表真的有這一天。
  return !Number.isNaN(ms) && new Date(ms).toISOString().slice(0, 10) === d ? d : TODAY;
}

export function useDate(): [string, (d: string) => void] {
  const [date, setDate] = useState(() => dateFrom(location.search));
  useEffect(() => { // 上一頁、下一頁：網址先變，畫面跟上
    const moved = () => setDate(dateFrom(location.search));
    addEventListener("popstate", moved);
    return () => removeEventListener("popstate", moved);
  }, []);
  useEffect(() => { // 分頁標籤、書籤和歷史清單都靠它分辨
    document.title = `${formatDate(date)} · 排程板`;
  }, [date]);
  const go = useCallback((d: string) => {
    const url = new URL(location.href); // 從現在的網址改起，其他參數才不會掉
    if (url.searchParams.get("date") === d) return;
    url.searchParams.set("date", d);
    history.pushState(null, "", url);
    setDate(d);
  }, []);
  return [date, go];
}
