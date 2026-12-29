// 排程板的假後端：零相依、資料放記憶體、「現在」固定在 2026-12-02 14:05。
// 用法：node server/api.ts [--port 8750] [--public DIR] [--latency 毫秒] [--seed normal|large|dirty]
import fs from "node:fs";
import http, { type IncomingMessage, type ServerResponse } from "node:http";
import path from "node:path";
import { randomBytes } from "node:crypto";
import type { AddressInfo } from "node:net";
import type { ApiError, Booking, LiveEvent } from "../shared/domain.ts";
import { NOW, seedData, type Seed } from "./data.ts";
import { validate } from "./rules.ts";

const TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
  ".svg": "image/svg+xml", ".json": "application/json; charset=utf-8", ".map": "application/json; charset=utf-8", ".webmanifest": "application/manifest+json",
};
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

export type Call = { method: string; path: string; status: number; user: string };
export type Options = {
  port?: number;
  publicDir?: string;
  /** 每個 /api 請求先等多久；可給函式，替不同請求指定不同延遲（重現競態用）。 */
  latency?: number | ((method: string, path: string) => number);
  seed?: Seed;
  /** 回傳 CSP 標頭；參數是這次回應的 nonce，HTML 裡的 __NONCE__ 會被換成同一個值。 */
  csp?: (nonce: string) => string;
  /** 先攔請求；回傳 true 代表已處理（SSR、錯誤注入用）。 */
  handler?: (req: IncomingMessage, res: ServerResponse) => boolean | Promise<boolean>;
};
export type Running = { url: string; calls: Call[]; reports: unknown[]; live: () => number; push: (e: LiveEvent) => void; dropLive: () => void; close: () => Promise<void> };

async function readJson(req: IncomingMessage): Promise<Record<string, unknown>> {
  let s = "";
  for await (const c of req) { s += c; if (s.length > 1e5) throw new Error("too large"); }
  const v: unknown = JSON.parse(s || "{}");
  if (typeof v !== "object" || v === null || Array.isArray(v)) throw new Error("not an object");
  return v as Record<string, unknown>;
}

export async function start(opts: Options = {}): Promise<Running> {
  const root = path.resolve(opts.publicDir ?? ".");
  let { rooms, bookings } = seedData(opts.seed ?? "normal");
  let nextId = 1000;
  let eventId = 0;
  const calls: Call[] = [], reports: unknown[] = [];
  const listeners = new Set<ServerResponse>();
  const keys = new Map<string, { status: number; body: unknown }>(); // Idempotency-Key → 第一次的回應
  const push = (e: LiveEvent) => { eventId++; for (const r of listeners) r.write(`id: ${eventId}\nevent: change\ndata: ${JSON.stringify(e)}\n\n`); };

  const server = http.createServer(async (req, res) => {
    const url = new URL(req.url ?? "/", "http://localhost");
    const p = decodeURIComponent(url.pathname), method = req.method ?? "GET";
    const user = String(req.headers["x-user"] ?? "yijun");
    const json = (status: number, body: unknown) => {
      calls.push({ method, path: p + url.search, status, user });
      res.writeHead(status, { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" });
      res.end(JSON.stringify(body));
    };
    const fail = (status: number, body: ApiError) => json(status, body);
    try {
      if (opts.handler && (await opts.handler(req, res))) return;
      if (p.startsWith("/api/")) {
        const wait = typeof opts.latency === "function" ? opts.latency(method, p + url.search) : (opts.latency ?? 0);
        if (p === "/api/events") {
          res.writeHead(200, { "content-type": "text/event-stream", "cache-control": "no-store" });
          res.write("retry: 300\n\n");
          listeners.add(res);
          calls.push({ method, path: p, status: 200, user });
          res.on("close", () => listeners.delete(res));
          return;
        }
        const body = method === "POST" || method === "PATCH" ? await readJson(req) : {};
        if (p === "/api/telemetry" && method === "POST") { reports.push(body); return json(202, {}); }
        if (wait) await sleep(wait);
        if (p === "/api/now") return json(200, { now: NOW });
        if (p === "/api/rooms") return json(200, rooms);
        if (p === "/api/reset" && method === "POST") { ({ rooms, bookings } = seedData(opts.seed ?? "normal")); keys.clear(); return json(200, { ok: true }); }
        if (p === "/api/bookings" && method === "GET") {
          const q = (k: string) => url.searchParams.get(k);
          return json(200, bookings.filter((b) => (!q("date") || b.date === q("date")) && (!q("room") || b.room === q("room")) && (!q("owner") || b.owner === q("owner"))));
        }
        if (p === "/api/bookings" && method === "POST") {
          const key = req.headers["idempotency-key"];
          const seen = typeof key === "string" ? keys.get(key) : undefined;
          if (seen) return json(seen.status, seen.body);
          const err = validate(body, rooms, bookings);
          if (err) return fail(err.status, err.body);
          const d = body as unknown as Booking; // validate 已檢查過這五欄
          const row: Booking = { id: nextId++, room: d.room, title: d.title.trim(), date: d.date, start: d.start, end: d.end, owner: user, bookedFor: typeof body.bookedFor === "string" && body.bookedFor ? body.bookedFor : null, version: 1 };
          bookings.push(row);
          if (typeof key === "string") keys.set(key, { status: 201, body: row });
          push({ type: "created", booking: row });
          return json(201, row);
        }
        const id = Number(p.match(/^\/api\/bookings\/(\d+)$/)?.[1]);
        if (id && (method === "PATCH" || method === "DELETE")) {
          const row = bookings.find((b) => b.id === id);
          if (!row) return fail(404, { code: "E-4040" });
          if (row.owner !== user) return fail(403, { code: "E-4030", rule: "R4" });
          if (method === "DELETE") { bookings = bookings.filter((b) => b !== row); push({ type: "deleted", booking: row }); return json(200, row); }
          if (req.headers["if-match"] && req.headers["if-match"] !== String(row.version)) return fail(412, { code: "E-4120", current: row });
          const next = { ...row, ...Object.fromEntries(["room", "title", "date", "start", "end"].filter((k) => k in body).map((k) => [k, body[k]])) } as Booking;
          const err = validate(next, rooms, bookings, id);
          if (err) return fail(err.status, err.body);
          next.version = row.version + 1;
          bookings = bookings.map((b) => (b.id === id ? next : b));
          push({ type: "updated", booking: next });
          return json(200, next);
        }
        return fail(404, { code: "E-4040" });
      }
      // 靜態檔。?wait=毫秒 模擬慢速資源；沒有副檔名的路徑回 index.html（單頁應用的網址）。
      let file = path.resolve(root, "." + (p.endsWith("/") ? p + "index.html" : p));
      if (!file.startsWith(root + path.sep)) { res.writeHead(403); return void res.end(); }
      if (!path.extname(file)) file = path.join(root, "index.html");
      if (!fs.existsSync(file) || !fs.statSync(file).isFile()) { res.writeHead(404, { "content-type": TYPES[".html"] }); return void res.end("<h1>404</h1>"); }
      const wait = Math.min(Number(url.searchParams.get("wait")) || 0, 5000);
      if (wait) await sleep(wait);
      const headers: Record<string, string> = { "content-type": TYPES[path.extname(file)] ?? "application/octet-stream", "cache-control": "no-store" };
      let data: Buffer | string = fs.readFileSync(file);
      if (path.extname(file) === ".html") {
        const nonce = randomBytes(16).toString("base64");
        if (opts.csp) headers["content-security-policy"] = opts.csp(nonce);
        data = data.toString("utf8").replaceAll("__NONCE__", nonce);
      }
      res.writeHead(200, headers);
      res.end(data);
    } catch (e) {
      if (!res.headersSent) fail(400, { code: "E-4000" }); else res.end();
      if (!(e instanceof SyntaxError)) console.error("後端錯誤：", e);
    }
  });
  await new Promise<void>((ok, no) => { server.once("error", no); server.listen(opts.port ?? 0, "127.0.0.1", ok); });
  return {
    url: `http://127.0.0.1:${(server.address() as AddressInfo).port}`, calls, reports, live: () => listeners.size, push,
    dropLive: () => { for (const r of listeners) r.destroy(); },
    close: () => new Promise<void>((r) => { server.close(() => r()); server.closeAllConnections(); }),
  };
}

if (import.meta.main) {
  const arg = (k: string, d: string) => { const i = process.argv.indexOf(`--${k}`); return i > 0 ? (process.argv[i + 1] ?? d) : d; };
  const s = await start({ port: Number(arg("port", "8750")), publicDir: arg("public", "."), latency: Number(arg("latency", "0")), seed: arg("seed", "normal") as Seed });
  console.log(`假後端：${s.url}（Ctrl-C 結束）`);
}
