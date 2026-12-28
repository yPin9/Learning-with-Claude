// 不開瀏覽器，直接對 API 問：同一個鍵在九種情況下會得到什麼？
import { randomUUID } from "node:crypto";
import { startIdem } from "./idem.mjs";

const WANT = { room: "taipei", title: "客戶會議", date: "2026-12-07", start: "10:00", end: "11:00", owner: "alice" };
const say = ({ status, body }) => `${status} ${body.code ?? `預約 #${body.id}`}`;
async function run(name, steps, opts) {
  const srv = await startIdem({ latency: 60, ...opts });
  const send = async (key, over = {}) => {
    const r = await fetch(srv.url + "/api/bookings", { method: "POST", headers: { "content-type": "application/json", ...(key && { "idempotency-key": `"${key}"` }) }, body: JSON.stringify({ ...WANT, ...over }) });
    return { status: r.status, body: await r.json() };
  };
  const out = await steps(send, srv, randomUUID());
  console.log(`${name}｜${out.map(say).join(" → ")}｜${(await srv.list("?date=2026-12-07")).length} 筆`);
  await srv.close();
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

console.log("情況｜依序得到｜實際訂到");
await run("沒有鍵，送兩次", async (send) => [await send(), await send()]);
await run("同一個鍵，送兩次", async (send, _, k) => [await send(k), await send(k)]);
await run("同一個鍵，第一次還沒做完又送，稍後再送", async (send, _, k) => { const a = send(k); await wait(20); const b = await send(k); return [b, await a, await send(k)]; });
await run("同一個鍵，但改了時間", async (send, _, k) => [await send(k), await send(k, { start: "14:00", end: "15:00" })]);
await run("換新的鍵，內容相同", async (send, _, k) => [await send(k), await send(randomUUID())]);
await run("別人用了相同的鍵", async (send, _, k) => [await send(k), await send(k, { owner: "bob" })]);
await run("先遇到衝突，對方取消後再送", async (send, srv, k) => { const b = await send(null, { owner: "bob" }); const first = await send(k); await fetch(`${srv.url}/api/bookings/${b.body.id}?user=bob`, { method: "DELETE" }); return [first, await send(k)]; });
await run("鍵過期之後再送", async (send, _, k) => { const a = await send(k); await wait(150); return [a, await send(k)]; }, { ttl: 100 });
await run("做完之後，鍵的紀錄遺失", async (send, srv, k) => { const a = await send(k); srv.seen.clear(); return [a, await send(k)]; });
