// 比 tools/rsc.ts 的 serve() 多三件事：把 cookie 交給程式、套用程式指定的狀態碼、可選的來源檢查。
import { AsyncLocalStorage } from "node:async_hooks";
import http from "node:http";
import type { AddressInfo } from "node:net";
import { Readable } from "node:stream";
import type { RscApp } from "../tools/rsc.ts";

type Ctx = { cookie: string; status: number };
const store = new AsyncLocalStorage<Ctx>();
Object.assign(globalThis, { __ctx: store });

export type Site = { url: string; close: () => Promise<void> };
export async function serve(app: RscApp, opts: { sameSite?: string; checkOrigin?: boolean } = {}): Promise<Site> {
  const server = http.createServer((req, res) => {
    const url = new URL(req.url ?? "/", `http://${req.headers.host}`);
    if (url.pathname === "/login") {
      res.writeHead(303, { location: "/", "set-cookie": `session=s-${url.searchParams.get("as")}; HttpOnly; Path=/${opts.sameSite ? `; SameSite=${opts.sameSite}` : ""}` });
      return void res.end();
    }
    const file = app.client.get(url.pathname.slice(1));
    if (file !== undefined) { res.writeHead(200, { "content-type": "text/javascript" }); return void res.end(file); }
    if (req.method !== "GET" && opts.checkOrigin && !sameOrigin(req.headers.origin, req.headers.host)) { res.writeHead(403); return void res.end("E-ORIGIN"); }
    const ctx: Ctx = { cookie: req.headers.cookie ?? "", status: 200 };
    void store.run(ctx, async () => {
      try {
        const headers = new Headers(Object.entries(req.headers).filter((e): e is [string, string] => typeof e[1] === "string"));
        const init: RequestInit = { method: req.method ?? "GET", headers };
        if (req.method === "POST") Object.assign(init, { body: Readable.toWeb(req), duplex: "half" });
        const r = await app.fetch(new Request(url, init));
        res.writeHead(ctx.status === 200 ? r.status : ctx.status, Object.fromEntries(r.headers));
        for await (const chunk of r.body as unknown as AsyncIterable<Uint8Array>) res.write(chunk);
      } catch { if (!res.headersSent) res.writeHead(500); }
      res.end();
    });
  });
  await new Promise<void>((ok) => server.listen(0, "127.0.0.1", ok));
  return { url: `http://127.0.0.1:${(server.address() as AddressInfo).port}`, close: () => new Promise((r) => { server.close(() => r()); server.closeAllConnections(); }) };
}

/** 沒有 Origin 也拒絕：瀏覽器送 POST 一定會帶，缺了就不是我們的頁面送的。 */
function sameOrigin(origin: string | undefined, host: string | undefined): boolean {
  return origin !== undefined && URL.canParse(origin) && new URL(origin).host === host;
}
