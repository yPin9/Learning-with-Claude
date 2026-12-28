// 建議後端加的東西：一支 GET /api/slots，並讓 409 附上替代時段。這裡寫成站在 app 前面的一層，因為本課不改 app/。
// 時間規則與衝突都用 app 自己的 validate()，推薦的時段就不會被後端拒絕。
import http from "node:http";
import { start, validate, ROOMS } from "../../app/server.mjs";
import { suggest } from "./public/slots.js";

export async function startWithSlots(opts = {}) {
  const up = await start(opts);
  const slots = async (want) => {
    const day = await (await fetch(`${up.url}/api/bookings?date=${want.date}`)).json();
    return suggest(want, ROOMS, (c) => !validate({ ...c, title: "x" }, day));
  };
  const server = http.createServer(async (req, res) => {
    const json = (status, body) => { res.writeHead(status, { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" }); res.end(JSON.stringify(body)); };
    try {
      const url = new URL(req.url, "http://x");
      if (url.pathname === "/api/slots") {
        const want = Object.fromEntries(url.searchParams), bad = validate({ ...want, title: "x" }, []);
        return bad ? json(bad.status, bad.body) : json(200, await slots(want));
      }
      const parts = []; for await (const c of req) parts.push(c);
      const r = await fetch(up.url + req.url, { method: req.method, body: parts.length ? Buffer.concat(parts) : undefined });
      if (r.status === 409) return json(409, { ...await r.json(), alternatives: await slots(JSON.parse(Buffer.concat(parts))) });
      res.writeHead(r.status, { "content-type": r.headers.get("content-type"), "cache-control": "no-store" });
      res.end(Buffer.from(await r.arrayBuffer()));
    } catch (e) { if (!res.headersSent) json(500, { code: "E-5000" }); else res.end(); }
  });
  await new Promise((ok) => server.listen(opts.port ?? 0, "127.0.0.1", ok));
  return { url: `http://127.0.0.1:${server.address().port}`, close: async () => { server.closeAllConnections(); await new Promise((r) => server.close(r)); await up.close(); } };
}
