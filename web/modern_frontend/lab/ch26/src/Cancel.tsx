// 同一個「取消」，四種先把它拿掉的寫法。?how=snapshot｜layer｜optimistic｜early
import { QueryClient, useMutation, useMutationState, useQuery } from "@tanstack/react-query";
import { startTransition, useLayoutEffect, useOptimistic } from "react";
import type { Booking } from "../../shared/domain.ts";
import { load, remove } from "./load.ts";

declare global {
  var __log: string[];
  var __refetch: () => void;
}
const DATE = "2026-12-03", queryKey = ["bookings", DATE];
const client = new QueryClient({ defaultOptions: { queries: { staleTime: 60_000, retry: false } } });
globalThis.__log = [];
globalThis.__refetch = () => void client.invalidateQueries({ queryKey }); // 扮演「別人改了一筆，重抓」
const useRows = () => useQuery({ queryKey, queryFn: ({ signal }) => load(DATE, signal) }, client).data ?? [];
const refetch = () => client.invalidateQueries({ queryKey });

function List({ rows, cancel }: { rows: Booking[]; cancel: (b: Booking) => void }) {
  const text = rows.map((b) => b.title).join("、") || "（空）";
  useLayoutEffect(() => { if (globalThis.__log.at(-1) !== text) globalThis.__log.push(text); }); // 量測用：每次提交的內容
  return <ul>{rows.map((b) => <li key={b.id}>{b.title} <button type="button" onClick={() => cancel(b)}>取消{b.title}</button></li>)}</ul>;
}

/** 直接改快取，先存一份快照，失敗就整份放回去。文件上最常見的寫法。 */
function Snapshot() {
  const rows = useRows();
  const m = useMutation({
    mutationFn: (b: Booking) => remove(b.id),
    onMutate: async (b) => {
      await client.cancelQueries({ queryKey });
      const before = client.getQueryData<Booking[]>(queryKey);
      client.setQueryData<Booking[]>(queryKey, (old) => old?.filter((x) => x.id !== b.id));
      return { before };
    },
    onError: (_e, _b, saved) => client.setQueryData(queryKey, saved?.before),
    onSettled: refetch,
  }, client);
  return <List rows={rows} cancel={(b) => m.mutate(b)} />;
}

/** 快取只放後端說過的話；「正在取消哪幾筆」另外記，畫的時候才扣掉。 */
function Layer() {
  const rows = useRows();
  const m = useMutation({ mutationKey: ["cancel"], mutationFn: (b: Booking) => remove(b.id), onSettled: refetch }, client);
  const going = useMutationState({ filters: { mutationKey: ["cancel"], status: "pending" }, select: (x) => (x.state.variables as Booking).id }, client); // 這個 mutationKey 只有上面那一個在用
  return <List rows={rows.filter((b) => !going.includes(b.id))} cancel={(b) => m.mutate(b)} />;
}

/** React 內建的 useOptimistic。early：沒有等重抓完成就結束。 */
function Optimistic({ early }: { early: boolean }) {
  const rows = useRows();
  const [shown, hide] = useOptimistic(rows, (list, id: number) => list.filter((b) => b.id !== id));
  const cancel = (b: Booking) => startTransition(async () => {
    hide(b.id);
    try { await remove(b.id); } catch { /* 量測只看清單；正式程式要告訴使用者 */ }
    if (early) void refetch(); else await refetch();
  });
  return <List rows={shown} cancel={cancel} />;
}
export function Cancel() {
  const how = new URLSearchParams(location.search).get("how");
  return how === "snapshot" ? <Snapshot /> : how === "layer" ? <Layer /> : <Optimistic early={how === "early"} />;
}
