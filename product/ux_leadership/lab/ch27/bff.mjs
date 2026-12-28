// 站在預約系統前面的一層後端（BFF）：多一支 /api/slots，409 也附上替代時段。不改 app/，規則直接用 app 的 validate。
import http from "node:http";
import path from "node:path";
import fs from "node:fs";
import { start, validate, ROOMS } from "../app/server.mjs";

const mins = (t) => { const [h, m] = t.split(":").map(Number); return h * 60 + m; };
const hhmm = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// rtt：每個請求固定加的網路延遲（假設值）；closeAt：把 R3 的關門時間改早，模擬規則變更。
export async function startBff({ rtt = 0, latency = 0, closeAt = "20:00", publicDir } = {}) {
  const up = await start({ latency });
  const log = []; // 每個 API 請求一筆：方法、路徑、狀態、回應位元組
  const check = (b, bookings) => (mins(b.end) > mins(closeAt) ? { status: 400, body: { code: "E-4012", field: "end", rule: "R3" } } : validate(b, bookings));

  const slots = (q, bookings) => {
    const need = mins(q.end) - mins(q.start), out = [];
    for (const r of ROOMS) {
      if (r.capacity < q.people) continue;
      for (let m = 480; m + need <= 1200; m += 30) {
        const c = { room: r.id, title: "x", date: q.date, start: hhmm(m), end: hhmm(m + need) };
        if (!check(c, bookings)) out.push({ room: r.id, start: c.start, end: c.end, away: Math.abs(m - mins(q.start)) });
      }
    }
    return out.sort((a, b) => a.away - b.away || (b.room === q.room) - (a.room === q.room)).slice(0, 3).map(({ away, ...s }) => s);
  };
  const upstream = async (p, init) => { const r = await fetch(up.url + p, init); return [r.status, await r.json()]; };

  const server = http.createServer(async (req, res) => {
    const url = new URL(req.url, "http://x");
    if (!url.pathname.startsWith("/api/")) {
      const f = path.join(publicDir, url.pathname);
      if (!f.startsWith(publicDir) || !fs.existsSync(f)) { res.writeHead(404); return res.end(); }
      res.writeHead(200, { "content-type": f.endsWith(".js") ? "text/javascript" : "text/html; charset=utf-8" });
      return res.end(fs.readFileSync(f));
    }
    let raw = ""; for await (const c of req) raw += c;
    await sleep(rtt);
    let status, body;
    if (url.pathname === "/api/slots") {
      const q = Object.fromEntries(url.searchParams); q.people = Number(q.people ?? 1);
      const [, bookings] = await upstream(`/api/bookings?date=${q.date}`);
      [status, body] = [200, slots(q, bookings)];
    } else if (url.pathname === "/api/bookings" && req.method === "POST") {
      const b = JSON.parse(raw), late = check(b, []);
      [status, body] = late ? [late.status, late.body] : await upstream("/api/bookings", { method: "POST", body: raw });
      if (status === 409) { const [, bookings] = await upstream(`/api/bookings?date=${b.date}`); body.alternatives = slots({ ...b, people: b.people ?? 1 }, bookings); }
    } else [status, body] = await upstream(url.pathname + url.search);
    const text = JSON.stringify(body);
    log.push({ call: `${req.method} ${url.pathname}`, status, bytes: Buffer.byteLength(text), text });
    res.writeHead(status, { "content-type": "application/json; charset=utf-8" }); res.end(text);
  });
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  return { url: `http://127.0.0.1:${server.address().port}`, log, close: async () => { server.closeAllConnections(); await new Promise((r) => server.close(r)); await up.close(); } };
}
