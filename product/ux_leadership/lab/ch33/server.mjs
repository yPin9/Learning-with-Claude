// 站在預約系統前面的一層：依 flag 決定送出哪一版前端，並收 RUM。API 只有一份，兩版前端共用。
import http from "node:http";
import { start } from "../app/server.mjs";
import { evaluate } from "./flags.mjs";

// flag 服務的替身：回傳整份設定。改 state.flags 就等於有人在後台按了開關。
export async function flagService(flags) {
  const state = { flags: structuredClone(flags) };
  const srv = http.createServer((q, r) => r.end(JSON.stringify(state.flags)));
  await new Promise((ok) => srv.listen(0, "127.0.0.1", ok));
  return { state, url: `http://127.0.0.1:${srv.address().port}`, close: () => new Promise((r) => { srv.closeAllConnections(); srv.close(r); }) };
}

export async function startFront({ source, dirs, poll = 200, timeout = 300, fallback = "v1" }) {
  const up = Object.fromEntries(await Promise.all(Object.entries(dirs).map(async ([k, dir]) => [k, await start({ publicDir: dir, latency: 0 })])));
  const api = Object.values(up)[0], exposures = [], rum = [];
  let flags = null; // 還沒拿到任何設定
  const refresh = async () => { try { flags = await (await fetch(source, { signal: AbortSignal.timeout(timeout) })).json(); } catch { /* 留著上一次成功的設定 */ } };
  await refresh();
  const timer = setInterval(refresh, poll); // 在背景更新，使用者的請求不必等 flag 服務

  const srv = http.createServer(async (req, res) => {
    const url = new URL(req.url, "http://x");
    let raw = ""; for await (const c of req) raw += c;
    if (url.pathname === "/rum") { rum.push(...[].concat(JSON.parse(raw))); res.writeHead(204); return res.end(); }
    const cookie = Object.fromEntries((req.headers.cookie ?? "").split("; ").filter(Boolean).map((c) => c.split("=")));
    const ctx = { user: cookie.user ?? "alice", tenant: cookie.tenant ?? "beichen" };
    const form = flags ? evaluate(flags["booking-form-v2"], ctx) : { value: fallback, reason: "拿不到設定，用程式裡的預設值" };
    // 版本在送出 HTML 時決定；js、css 的網址補上 ?v=，否則剛好在這時候關閉，會變成新頁面配舊程式
    const html = !url.pathname.includes(".") || url.pathname.endsWith(".html");
    const ver = url.searchParams.get("v") ?? form.value;
    if (html && url.pathname === "/book.html") exposures.push({ ...ctx, flag: "booking-form-v2", ...form });
    const base = url.pathname.startsWith("/api/") ? api : up[ver] ?? up[fallback];
    const r = await fetch(base.url + url.pathname + url.search, { method: req.method, headers: { "content-type": "application/json" }, body: raw || undefined });
    let body = Buffer.from(await r.arrayBuffer());
    if (html) body = Buffer.from(body.toString().replace(/((?:src|href)="\/[\w-]+\.(?:js|css))"/g, `$1?v=${ver}"`).replace("<html ", `<html data-form="${ver}" `));
    if (/\.js$/.test(url.pathname)) body = Buffer.from(body.toString().replace(/from "(\.\/[\w-]+\.js)"/g, `from "$1?v=${ver}"`));
    res.writeHead(r.status, { "content-type": r.headers.get("content-type") ?? "text/plain", "cache-control": "no-store" });
    res.end(body);
  });
  await new Promise((ok) => srv.listen(0, "127.0.0.1", ok));
  return { url: `http://127.0.0.1:${srv.address().port}`, exposures, rum, close: async () => { clearInterval(timer); srv.closeAllConnections(); await new Promise((r) => srv.close(r)); await Promise.all(Object.values(up).map((s) => s.close())); } };
}
