// 讀和寫交錯、寫和寫交錯。前半在排程板上做，後半直接對 API，因為排程板還沒有修改預約的畫面。
import type { Booking } from "../shared/domain.ts";
import { start } from "../server/api.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const APPS = [["v1", []], ["ch25/app", ["ch25/app"]]] as const;
const ghost: Record<string, string[]> = {}, storm: Record<string, number> = {};

for (const [name, overlays] of APPS) {
  await stage({ overlays: [...overlays] }, async ({ page, server }) => {
    const titles = async () => (await page.locator(".block").allInnerTexts()).map((t) => t.split("（")[0]!).toSorted();
    const other = (start: string, end: string) => page.request.post(`${server.url}/api/bookings`, { headers: { "x-user": "azhe" }, data: { room: "seoul", title: "面試", date: "2026-12-02", start, end } });
    await page.locator('[data-id="6"]').first().waitFor();
    await sleep(100);

    // 阿哲訂了一間，畫面自動重抓。這次重抓的回應在回程的路上慢了 600 毫秒。
    let slow = 0;
    await page.route("**/api/bookings?*", async (r) => {
      if (slow++) return r.continue();
      const reply = await r.fetch(); // 後端在這一刻就已經決定內容
      await sleep(600);
      await r.fulfill({ response: reply }).catch(() => {}); // 頁面可能已經不要了
    });
    await other("17:00", "17:30");
    await sleep(150);
    await page.locator('#mine li[data-id="6"]').getByRole("button").click(); // 怡君取消「供應商來訪」
    await sleep(200);
    const soon = await titles();
    await sleep(600);
    const later = await titles();
    if (!slow) throw new Error("沒有攔到重抓，實驗無效");
    ghost[name] = later;
    console.log(`${name}\n  取消後 0.2 秒：${soon.join("、")}\n  再過 0.6 秒：${later.join("、")}`);
  });
}
console.log("-- 每 0.1 秒有人改一筆，連續 1.5 秒；每次重抓要 0.3 秒");
for (const [name, overlays] of APPS) {
  await stage({ overlays: [...overlays], server: { latency: (m) => (m === "GET" ? 300 : 0) } }, async ({ page, server }) => {
    await page.locator('[data-id="6"]').first().waitFor();
    await sleep(100);
    const before = await page.locator(".block").count();
    for (let i = 0; i < 15; i++) {
      server.push({ type: "updated", booking: { id: 5 } as Booking }); // 畫面只當成「有變動」，不讀內容
      if (i === 0) await page.request.post(`${server.url}/api/bookings`, { headers: { "x-user": "azhe" }, data: { room: "seoul", title: "面試", date: "2026-12-02", start: "17:00", end: "17:30" } });
      if (storm[name] === undefined && (await page.locator(".block").count()) > before) storm[name] = i;
      await sleep(100);
    }
    const inTime = storm[name] !== undefined;
    await sleep(500);
    console.log(`${name}：${inTime ? "變動期間就看到新的一筆" : "變動期間一直是舊的"}，停下來之後 ${(await page.locator(".block").count()) > before ? "看到了" : "仍然沒有"}`);
  });
}

// ---- 寫和寫：Tokyo 12/3 14:00–16:00「客戶簡報」。怡君想提早結束，另一個分頁想改到 Taipei 之外的時間。
const KEY = 2;
type Api = { get: () => Promise<Booking>; patch: (body: object, version?: number) => Promise<{ status: number; body: Booking & { current?: Booking } }>; close: () => Promise<void> };
async function api(latency?: (method: string) => number): Promise<Api> {
  const s = await start(latency ? { latency } : {});
  return {
    get: async () => ((await (await fetch(`${s.url}/api/bookings?date=2026-12-03`)).json()) as Booking[]).find((b) => b.id === KEY)!, // 種子資料裡一定有
    patch: async (body, version) => {
      const r = await fetch(`${s.url}/api/bookings/${KEY}`, { method: "PATCH", body: JSON.stringify(body), headers: version ? { "if-match": String(version) } : {} });
      return { status: r.status, body: (await r.json()) as Booking & { current?: Booking } };
    },
    close: s.close,
  };
}
const show = (b: Booking) => `${b.start}–${b.end}「${b.title}」`;
const end: Record<string, string> = {};
console.log("-- 兩個分頁都讀到 14:00–16:00「客戶簡報」。甲改成 15:00 開始，乙改成 17:00 結束");
for (const [name, whole, guard] of [["送整筆", true, false], ["只送改的欄位", false, false], ["只送改的欄位＋If-Match", false, true]] as const) {
  const s = await api(), first = await s.get();
  const a = { ...first, start: "15:00" }, b = { ...first, end: "17:00" };
  const one = await s.patch(whole ? a : { start: a.start }, guard ? first.version : undefined);
  const two = await s.patch(whole ? b : { end: b.end }, guard ? first.version : undefined);
  end[name] = show(await s.get());
  console.log(`${name}：甲 ${one.status}、乙 ${two.status}，最後 ${end[name]}`);
  if (two.status === 412) console.log(`  乙收到 ${JSON.stringify(two.body).slice(0, 17)}…，附上目前的內容 ${show(two.body.current!)}`); // E-4120 一定附 current
  await s.close();
}

console.log("-- 同一個人很快改兩次結束時間：先 17:00，再 18:00；第一個請求比較慢");
for (const [name, queue] of [["改了就送", false], ["排隊，前一個回來才送下一個", true]] as const) {
  let n = 0;
  const s = await api((m) => (m === "PATCH" && n++ === 0 ? 200 : 0));
  const p = s.patch({ end: "17:00" });
  if (queue) await p; else await sleep(30);
  await Promise.all([p, s.patch({ end: "18:00" })]);
  end[name] = show(await s.get());
  console.log(`${name}：最後 ${end[name]}`);
  await s.close();
}

check("v1 取消過的預約又回來了", ghost.v1!.includes("供應商來訪"));
check("ch25/app 不會回來，阿哲的也看得到", !ghost["ch25/app"]!.includes("供應商來訪") && ghost["ch25/app"]!.includes("面試"));
check("一直取消重抓，變動期間看不到新的", storm.v1 !== undefined && storm["ch25/app"] === undefined);
check("送整筆會蓋掉別人的修改", end["送整筆"]!.startsWith("14:00–17:00"));
check("只送改的欄位，拼出沒有人要的時段", end["只送改的欄位"]!.startsWith("15:00–17:00"));
check("帶版本時，後到的被擋下", end["只送改的欄位＋If-Match"]!.startsWith("15:00–16:00"));
check("寫入也要排順序", end["改了就送"]!.includes("17:00") && end["排隊，前一個回來才送下一個"]!.includes("18:00"));
finish();
