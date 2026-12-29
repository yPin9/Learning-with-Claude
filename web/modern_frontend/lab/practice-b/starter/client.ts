// 起點。簽名是故意寫鬆的：先讓行為正確，再把型別收緊。
import type { Params } from "../../ch09/path.ts";

export type ClientOptions = { baseUrl?: string; fetch?: typeof fetch };
export type Example = Params<"/api/bookings/:id">; // { id: string }，從這裡接

export function createClient(options: ClientOptions = {}) {
  void options; // baseUrl 接在路徑前面；fetch 沒給就用內建的
  return async function client(key: string, input?: unknown): Promise<unknown> {
    void input;
    throw new Error(`還沒寫：${key}`);
  };
}
