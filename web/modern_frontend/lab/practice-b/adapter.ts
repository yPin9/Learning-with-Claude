// 過渡用：讓舊的呼叫端照舊「成功拿資料、失敗接例外」，畫面可以一個一個換。
import { start } from "../server/api.ts";
import { createClient, type Failure, type Result } from "./solution/client.ts";

export class RequestFailed extends Error {
  readonly failure: Failure;
  constructor(failure: Failure) { super(failure.code); this.failure = failure; }
}
async function orThrow<T>(pending: Promise<Result<T>>): Promise<T> {
  const r = await pending;
  if (r.ok) return r.data;
  throw new RequestFailed(r.error);
}
export const makeApi = (baseUrl = "") => {
  const client = createClient({ baseUrl });
  return {
    getRooms: () => orThrow(client("GET /api/rooms")),
    getBookings: (date: string) => orThrow(client("GET /api/bookings", { query: { date } })),
    cancelBooking: (id: number) => orThrow(client("DELETE /api/bookings/:id", { params: { id } })),
  };
};
if (import.meta.main) {
  const server = await start(), api = makeApi(server.url);
  try {
    console.log(`會議室 ${(await api.getRooms()).length} 間`);
    await api.cancelBooking(4).catch((e: unknown) => console.log(e instanceof RequestFailed ? `舊的接法照樣收到 ${e.failure.code}` : e));
  } finally { await server.close(); }
}
