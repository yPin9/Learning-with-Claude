// 測試共用的舞台：真的假後端，接在 fetch 後面。被測的程式一行都不用替換。
import { afterEach, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { BoardProvider } from "@app/BoardContext.tsx";
import type { ReactNode } from "react";
import { start, type Options, type Running } from "../server/api.ts";

/** jsdom 沒有 EventSource。這個替身只記得「現在開著幾條」，也能假裝伺服器通知。 */
export class FakeEventSource extends EventTarget {
  static open = new Set<FakeEventSource>();
  readonly url: string;
  constructor(url: string) { super(); this.url = url; FakeEventSource.open.add(this); }
  close(): void { FakeEventSource.open.delete(this); }
}

const servers: Running[] = [];
/** sent 記下畫面送出過的請求，包括後來被取消、後端根本沒收到的。 */
export async function backend(opts: Options = {}): Promise<Running & { sent: string[] }> {
  const server = await start(opts), real = globalThis.fetch, sent: string[] = [];
  servers.push(server);
  vi.stubGlobal("EventSource", FakeEventSource);
  vi.stubGlobal("fetch", (path: string, init?: RequestInit) => { sent.push(path); return real(server.url + path, init); }); // Node 的 fetch 不認得「/api/…」這種相對路徑
  return { ...server, sent };
}

afterEach(async () => {
  cleanup(); // 先卸載元件，再關後端
  vi.unstubAllGlobals();
  FakeEventSource.open.clear();
  history.replaceState(null, "", "/"); // 同一個檔案的測試共用一份 jsdom，網址會留給下一個測試
  await Promise.all(servers.splice(0).map((s) => s.close()));
});

/** 把一個元件放進它平常所在的環境。 */
export function show(ui: ReactNode) {
  const user = userEvent.setup();
  render(<BoardProvider>{ui}</BoardProvider>);
  return { user, screen };
}
