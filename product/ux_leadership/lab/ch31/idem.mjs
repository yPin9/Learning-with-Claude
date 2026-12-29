// 站在預約系統前面的一層：認得 Idempotency-Key，同一個意圖只執行一次。不改 app/。
// 也負責製造故障：srv.lose＝N 代表接下來 N 個訂房請求做完了，但回應在半路遺失。
import http from "node:http";
import { createHash } from "node:crypto";
import { start } from "../app/server.mjs";

const DAY = 24 * 60 * 60 * 1000;
const FORMAT = /^"[\w-]{16,64}"$/; // 標準草案規定值是帶雙引號的字串；長度與字元是這支 API 自己訂的

export async function startIdem({ publicDir, latency = 800, ttl = DAY, useKeys = true } = {}) {
  const up = await start({ publicDir, latency });
  const seen = new Map(); // 「誰＋鍵」→ { print, at, reply }；reply 是 null 代表還在處理
  const srv = { lose: 0, posts: [], seen };

  async function forward(req, raw) {
    const r = await fetch(up.url + req.url, { method: req.method, headers: { "content-type": "application/json" }, body: raw || undefined });
    return { status: r.status, type: r.headers.get("content-type"), body: Buffer.from(await r.arrayBuffer()) };
  }
  const problem = (status, code) => ({ status, type: "application/json; charset=utf-8", body: JSON.stringify({ code }) });

  async function once(req, raw) {
    const key = req.headers["idempotency-key"];
    if (!useKeys || key === undefined) return forward(req, raw); // 舊的前端照常運作
    if (!FORMAT.test(key)) return problem(400, "E-4001");
    const id = `${JSON.parse(raw).owner}:${key}`; // 真實系統要用登入的身分，不能相信請求內容
    const print = createHash("sha256").update(raw).digest("hex");
    const old = seen.get(id);
    if (old && Date.now() - old.at < ttl) {
      if (old.print !== print) return problem(422, "E-4220"); // 同一個鍵、不同內容
      return old.reply ?? problem(409, "E-4091"); // 做完了就重播；還在做就請對方等一下
    }
    seen.set(id, { print, at: Date.now(), reply: null }); // 先占住，再開始做
    let reply;
    try { reply = await forward(req, raw); } finally {
      if (reply?.status === 201) seen.get(id).reply = reply; else seen.delete(id); // 失敗沒有留下任何改變，下次可以重新做
    }
    return reply;
  }

  const server = http.createServer(async (req, res) => {
    let raw = ""; for await (const c of req) raw += c;
    const booking = req.method === "POST" && req.url === "/api/bookings";
    const lost = booking && srv.lose > 0;
    if (lost) srv.lose--;
    if (booking) srv.posts.push(req.headers["idempotency-key"] ?? "");
    const r = await (booking ? once(req, raw) : forward(req, raw)).catch(() => problem(502, "E-5020"));
    if (lost) return req.socket.destroy();
    res.writeHead(r.status, { "content-type": r.type, "cache-control": "no-store" });
    res.end(r.body);
  });
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  srv.url = `http://127.0.0.1:${server.address().port}`;
  srv.list = async (q = "") => (await fetch(`${up.url}/api/bookings${q}`)).json();
  srv.close = async () => { server.closeAllConnections(); await new Promise((r) => server.close(r)); await up.close(); };
  return srv;
}
