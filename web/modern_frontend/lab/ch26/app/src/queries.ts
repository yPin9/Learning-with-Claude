import { QueryClient, queryOptions } from "@tanstack/react-query";
import type { Booking } from "../../shared/domain.ts";
import { getBookings, getRooms, RequestFailed } from "./api.ts";

/** 4xx 再試也一樣，只重試連線問題與 5xx，最多兩次。預設是三次，要等約 7 秒才承認失敗。 */
const retry = (times: number, e: Error) => times < 2 && !(e instanceof RequestFailed && e.status < 500);

export const client = new QueryClient({ defaultOptions: { queries: { staleTime: 30_000, retry }, mutations: { networkMode: "always" } } }); // 離線時取消要當場失敗。預設會暫停，畫面卻像已經取消
client.mount(); // 開始聽「切回分頁」與「恢復連線」。平常由 QueryClientProvider 呼叫；我們直接把 client 傳給 hook，要自己來

/** key 和「怎麼抓」寫在一起，用的人不必自己拼 key。queryFn 用到的變數，key 都要有。 */
export const bookingsOn = (date: string) => queryOptions({
  queryKey: ["bookings", date],
  queryFn: ({ signal }) => getBookings(date, AbortSignal.any([signal, AbortSignal.timeout(10_000)])),
});
/** 會議室一年改不了幾次，十分鐘內不重抓。Ch 28 會把 BoardContext 裡的那個 effect 換成它。 */
export const allRooms = queryOptions({ queryKey: ["rooms"], queryFn: ({ signal }) => getRooms(signal), staleTime: 600_000 });
export const stillThere = (b: Booking) => client.getQueryData(bookingsOn(b.date).queryKey)?.some((x) => x.id === b.id) ?? false;
export const refetchBookings = () => client.invalidateQueries({ queryKey: ["bookings"] });
