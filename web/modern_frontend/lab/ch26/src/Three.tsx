// 三個互不相干的小元件，都要同一天的預約。資料從哪裡來，用網址的 ?how= 選。
import { QueryClient, QueryClientProvider, useQuery as useTanStack } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { addDays, type Booking } from "../../shared/domain.ts";
import { useQuery } from "../mini/useQuery.ts";
import { load } from "./load.ts";

const params = new URLSearchParams(location.search), how = params.get("how"), staleTime = Number(params.get("stale") ?? 0);
const client = new QueryClient();

function useEffectDay(date: string): Booking[] | undefined {
  const [got, setGot] = useState<{ date: string; rows: Booking[] }>();
  useEffect(() => {
    const c = new AbortController();
    load(date, c.signal).then((rows) => setGot({ date, rows }), () => {});
    return () => c.abort();
  }, [date]);
  return got?.date === date ? got.rows : undefined;
}
function useMiniDay(date: string): Booking[] | undefined {
  const q = useQuery(["bookings", date], (signal) => load(date, signal), staleTime);
  return "data" in q ? q.data : undefined;
}
function useTanStackDay(date: string): Booking[] | undefined {
  return useTanStack({ queryKey: ["bookings", date], queryFn: ({ signal }) => load(date, signal), staleTime }).data;
}
/** key 漏寫了日期：快取以為每天都是同一份。 */
function useWrongKey(date: string): Booking[] | undefined {
  return useTanStack({ queryKey: ["bookings"], queryFn: ({ signal }) => load(date, signal), staleTime }).data;
}
const useDay = how === "effect" ? useEffectDay : how === "mini" ? useMiniDay : how === "wrong" ? useWrongKey : useTanStackDay; // 整頁只選一次

function Count({ date }: { date: string }) {
  return <p id="count">{useDay(date)?.length ?? "…"} 筆</p>;
}
function Titles({ date }: { date: string }) {
  return <p id="titles">{useDay(date)?.map((b) => b.title).join("、") ?? "讀取中"}</p>;
}
function Mine({ date }: { date: string }) {
  return <p id="mine">我訂的：{useDay(date)?.filter((b) => b.owner === "yijun").length ?? "…"}</p>;
}
export function Three() {
  const [date, setDate] = useState("2026-12-02");
  return (
    <QueryClientProvider client={client}>
      <button type="button" onClick={() => setDate((d) => addDays(d, -1))}>前一天</button>
      <h1>{date}</h1>
      <button type="button" onClick={() => setDate((d) => addDays(d, 1))}>後一天</button>
      <Count date={date} />
      <Titles date={date} />
      <Mine date={date} />
    </QueryClientProvider>
  );
}
