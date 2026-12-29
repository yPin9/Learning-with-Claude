// 預約系統示範 app：零相依、資料放記憶體、「現在」固定，方便每次重跑得到相同結果。
// 用法：node app/server.mjs [--port 8741] [--public app/public] [--latency 800]
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
export const NOW = "2026-12-02T14:05";
export const ROOMS = [
  { id: "taipei", name: "Taipei", capacity: 6, equipment: ["螢幕"] },
  { id: "tokyo", name: "Tokyo", capacity: 12, equipment: ["視訊設備", "白板"] },
  { id: "seoul", name: "Seoul", capacity: 4, equipment: [] },
];
const SEED = [
  { id: 1, room: "taipei", title: "週會", date: "2026-12-03", start: "10:00", end: "11:00", owner: "alice" },
  { id: 2, room: "tokyo", title: "客戶簡報", date: "2026-12-03", start: "14:00", end: "16:00", owner: "bob" },
  { id: 3, room: "taipei", title: "設計評審", date: "2026-12-04", start: "14:00", end: "15:30", owner: "alice" },
  { id: 4, room: "seoul", title: "一對一", date: "2026-12-04", start: "09:00", end: "09:30", owner: "carol" },
];
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".json": "application/json; charset=utf-8", ".webmanifest": "application/manifest+json" };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const mins = (t) => { const [h, m] = t.split(":").map(Number); return h * 60 + m; };

// R1 不重疊（半開區間）、R2 結束晚於開始、R3 08:00–20:00、P1 最長 4 小時；R4（只有預約人能取消）在 DELETE 檢查。
export function validate(b, bookings) {
  const bad = (field, rule) => ({ status: 400, body: { code: "E-4012", field, rule } });
  if (!ROOMS.some((r) => r.id === b.room)) return bad("room", "room");
  if (!b.title?.trim()) return bad("title", "required");
  if (!/^\d{4}-\d{2}-\d{2}$/.test(b.date ?? "") || Number.isNaN(Date.parse(b.date))) return bad("date", "format");
  for (const f of ["start", "end"]) if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(b[f] ?? "")) return bad(f, "format");
  if (`${b.date}T${b.start}` < NOW) return bad("start", "past");
  if (mins(b.end) <= mins(b.start)) return bad("end", "R2");
  if (mins(b.start) < 480 || mins(b.end) > 1200) return bad("start", "R3");
  if (mins(b.end) - mins(b.start) > 240) return bad("end", "P1");
  const hit = bookings.find((x) => x.room === b.room && x.date === b.date && mins(b.start) < mins(x.end) && mins(x.start) < mins(b.end));
  if (hit) return { status: 409, body: { code: "E-4090", rule: "R1", conflict: { start: hit.start, end: hit.end } } };
  return null;
}

export function createApp({ publicDir = path.join(HERE, "public"), latency = 800 } = {}) {
  const root = path.resolve(publicDir);
  let bookings, nextId;
  const reset = () => { bookings = structuredClone(SEED); nextId = 100; };
  reset();
  const json = (res, status, body) => { res.writeHead(status, { "content-type": TYPES[".json"], "cache-control": "no-store" }); res.end(JSON.stringify(body)); };
  const readBody = async (req) => { let s = ""; for await (const c of req) { s += c; if (s.length > 1e5) throw new Error("too large"); } return JSON.parse(s || "{}"); };

  return http.createServer(async (req, res) => {
    try {
      const url = new URL(req.url, "http://localhost");
      const p = decodeURIComponent(url.pathname);
      if (p === "/api/now") return json(res, 200, { now: NOW });
      if (p === "/api/reset" && req.method === "POST") { reset(); return json(res, 200, { ok: true }); }
      if (p === "/api/rooms") return json(res, 200, ROOMS);
      if (p === "/api/bookings" && req.method === "GET") {
        const f = (k) => url.searchParams.get(k);
        return json(res, 200, bookings.filter((b) => ["owner", "room", "date"].every((k) => !f(k) || b[k] === f(k))));
      }
      if (p === "/api/bookings" && req.method === "POST") {
        const b = await readBody(req);
        await sleep(latency);
        const err = validate(b, bookings);
        if (err) return json(res, err.status, err.body);
        const { room, title, date, start, end, owner = "alice" } = b;
        const row = { id: nextId++, room, title, date, start, end, owner };
        bookings.push(row);
        return json(res, 201, row);
      }
      const del = p.match(/^\/api\/bookings\/(\d+)$/);
      if (del && req.method === "DELETE") {
        const row = bookings.find((b) => b.id === Number(del[1]));
        if (!row) return json(res, 404, { code: "E-4040" });
        if (row.owner !== (url.searchParams.get("user") ?? "alice")) return json(res, 403, { code: "E-4030", rule: "R4" });
        bookings = bookings.filter((b) => b !== row);
        return json(res, 200, row);
      }
      if (p.startsWith("/api/")) return json(res, 404, { code: "E-4040" });

      const file = path.resolve(root, "." + (p.endsWith("/") ? p + "index.html" : p));
      if (file !== root && !file.startsWith(root + path.sep)) { res.writeHead(403); return res.end(); }
      if (!fs.existsSync(file) || !fs.statSync(file).isFile()) { res.writeHead(404, { "content-type": TYPES[".html"] }); return res.end("<h1>404</h1>"); }
      const wait = Math.min(Number(url.searchParams.get("wait")) || 0, 5000); // 靜態檔可用 ?wait=毫秒 模擬慢速資源
      if (wait) await sleep(wait);
      res.writeHead(200, { "content-type": TYPES[path.extname(file)] ?? "application/octet-stream", "cache-control": "no-store" });
      fs.createReadStream(file).pipe(res);
    } catch (e) {
      if (!res.headersSent) json(res, 400, { code: "E-4000", message: String(e.message) }); else res.end();
    }
  });
}

// 給測試腳本用：port 0 會挑一個空的 port，避免互相衝突。
export async function start(opts = {}) {
  const server = createApp(opts);
  await new Promise((ok, no) => { server.once("error", no); server.listen(opts.port ?? 0, "127.0.0.1", ok); });
  return { url: `http://127.0.0.1:${server.address().port}`, close: () => new Promise((r) => { server.closeAllConnections(); server.close(r); }) };
}

if (process.argv[1] && import.meta.url === pathToFileURL(fs.realpathSync(process.argv[1])).href) {
  const arg = (k, d) => { const i = process.argv.indexOf(`--${k}`); return i > 0 ? process.argv[i + 1] : d; };
  const { url } = await start({ port: Number(arg("port", process.env.UXLAB_PORT ?? 8741)), publicDir: arg("public", path.join(HERE, "public")), latency: Number(arg("latency", 800)) });
  console.log(`預約系統：${url}（Ctrl-C 結束）`);
}
