// 同樣三次變動，四種方法各送出幾個請求、多久才知道。全部在 Node 裡跑，不開瀏覽器。
import { createHash } from "node:crypto";
import http from "node:http";
import type { AddressInfo, Socket } from "node:net";
import { check, finish } from "../tools/check.ts";

const CHANGES = [350, 1250, 2150], END = 2700, POLL = 500;
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
let version = 0, requests = 0;
const waiting = new Set<() => void>(), streams = new Set<http.ServerResponse>(), sockets = new Set<Socket>();

const server = http.createServer(async (req, res) => {
  requests++;
  const url = new URL(req.url!, "http://x"); // 伺服器端一定有 url
  if (url.pathname === "/stream") { // SSE：回應不結束，一段一段寫
    res.writeHead(200, { "content-type": "text/event-stream" }).write(": 連上了\n\n");
    streams.add(res);
    res.on("close", () => streams.delete(res));
    return;
  }
  if (url.pathname === "/long" && Number(url.searchParams.get("seen")) === version) await new Promise<void>((r) => waiting.add(r)); // 長輪詢：沒有新的就先不回
  res.end(String(version));
});
server.on("upgrade", (req, socket: Socket) => { // WebSocket：用 HTTP 握手，之後改講自己的格式
  requests++;
  const accept = createHash("sha1").update(`${req.headers["sec-websocket-key"]}258EAFA5-E914-47DA-95CA-C5AB0DC85B11`).digest("base64");
  socket.write(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${accept}\r\n\r\n`);
  sockets.add(socket);
  socket.on("error", () => {}).on("close", () => sockets.delete(socket));
});
function change() {
  version++;
  for (const r of waiting) r();
  waiting.clear();
  for (const s of streams) s.write(`event: change\ndata: ${version}\n\n`);
  const text = Buffer.from(String(version));
  for (const s of sockets) s.write(Buffer.concat([Buffer.from([0x81, text.length]), text])); // 0x81＝一則完整的文字訊息
}
await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
const base = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;

type Way = (learn: (v: number) => void, signal: AbortSignal) => Promise<void>;
const WAYS: Record<string, Way> = {
  "輪詢，每 500 毫秒": async (learn, signal) => { while (!signal.aborted) { learn(Number(await (await fetch(base)).text())); await sleep(POLL); } },
  長輪詢: async (learn, signal) => { for (let seen = 0; !signal.aborted;) { seen = Number(await (await fetch(`${base}/long?seen=${seen}`, { signal })).text()); learn(seen); } },
  SSE: async (learn, signal) => {
    const res = await fetch(`${base}/stream`, { signal });
    for await (const chunk of res.body!.pipeThrough(new TextDecoderStream())) { const m = chunk.match(/^data: (\d+)$/m); if (m) learn(Number(m[1])); }
  },
  WebSocket: async (learn, signal) => {
    const ws = new WebSocket(base.replace("http", "ws"));
    ws.onmessage = (e) => learn(Number(e.data));
    await new Promise<void>((r) => signal.addEventListener("abort", () => r()));
    ws.close();
  },
};
const rows: { name: string; requests: number; late: number }[] = [];
for (const [name, way] of Object.entries(WAYS)) {
  version = 0; requests = 0;
  const stop = new AbortController(), changed: number[] = [], learned: number[] = [], from = performance.now();
  const run = way((v) => { if (v > 0 && learned[v] === undefined) learned[v] = performance.now(); }, stop.signal).catch((e: unknown) => { if (!stop.signal.aborted) throw e; });
  for (const at of CHANGES) { await sleep(at - (performance.now() - from)); changed[version + 1] = performance.now(); change(); }
  await sleep(END - (performance.now() - from));
  stop.abort();
  for (const r of waiting) r();
  await run;
  const late = CHANGES.map((_, i) => learned[i + 1]! - changed[i + 1]!); // 沒學到會是 NaN，下面會失敗
  if (late.some(Number.isNaN)) throw new Error(`${name} 漏掉了變動，量測無效`);
  rows.push({ name, requests, late: Math.max(...late) });
  console.log(`${name}：${requests} 個請求，最慢 ${Math.max(...late) < 60 ? "幾乎立刻" : `約 ${(Math.max(...late) / 1000).toFixed(1)} 秒後`}知道`);
}
server.close(); server.closeAllConnections();
for (const s of sockets) s.destroy();
check("推送的兩種只開一條連線", rows[2]!.requests === 1 && rows[3]!.requests === 1);
check("只有輪詢會晚知道", rows[0]!.late > 60 && rows.slice(1).every((r) => r.late < 60));
finish();
