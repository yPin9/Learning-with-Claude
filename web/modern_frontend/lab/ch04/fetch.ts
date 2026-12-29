// 抓三間會議室的預約，每個請求固定 200 毫秒。循序、平行、其中一個失敗、逾時取消。
import { start } from "../server/api.ts";
import type { Booking } from "../shared/domain.ts";

const server = await start({ latency: (_, p) => (p.includes("slow") ? 2000 : 200) });
const ROOMS = ["taipei", "tokyo", "seoul"];
async function get(room: string, signal?: AbortSignal): Promise<Booking[]> {
  const res = await fetch(`${server.url}/api/bookings?room=${room}`, { signal: signal ?? null });
  if (room === "broken") throw new Error("broken 這間讀不到");
  return (await res.json()) as Booking[]; // 示範用；真的要檢查，見 Ch 10
}
async function time(name: string, work: () => Promise<string>) {
  const t = performance.now(), result = await work();
  console.log(`${name}：約 ${Math.round((performance.now() - t) / 100) * 100} ms，${result}`);
}
try {
  await time("迴圈裡 await", async () => {
    let n = 0;
    for (const r of ROOMS) n += (await get(r)).length;
    return `${n} 筆`;
  });
  await time("Promise.all", async () => {
    const all = await Promise.all(ROOMS.map((r) => get(r)));
    return `${all.flat().length} 筆`;
  });
  await time("forEach 裡 await", async () => {
    let n = 0;
    ROOMS.forEach(async (r) => { n += (await get(r)).length; });
    return `${n} 筆`;
  });
  await time("all 有一個失敗", async () => {
    try { return `${(await Promise.all(["taipei", "broken"].map((r) => get(r)))).length} 間`; }
    catch (e) { return `全部拿不到：${(e as Error).message}`; }
  });
  await time("allSettled", async () => {
    const all = await Promise.allSettled(["taipei", "broken"].map((r) => get(r)));
    return all.map((r) => (r.status === "fulfilled" ? `${r.value.length} 筆` : `失敗`)).join("、");
  });
  await time("500 ms 就放棄", async () => {
    try { await get("slow", AbortSignal.timeout(500)); return "拿到了"; }
    catch (e) { return (e as Error).name; }
  });
  await time("手動取消", async () => {
    const c = new AbortController();
    setTimeout(() => c.abort(), 100);
    try { await get("slow", c.signal); return "拿到了"; }
    catch (e) { return (e as Error).name; }
  });
} finally { await server.close(); }
