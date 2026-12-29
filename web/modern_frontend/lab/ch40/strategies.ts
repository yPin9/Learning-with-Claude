// 五種快取策略各跑一遍：第一次、內容換新之後的兩次、斷線、斷線又沒快取。數每一步有沒有用到網路。
import { settled, visitor } from "./site.ts";

const SW = `
const put = async (req, res) => { if (res.ok) await (await caches.open("c")).put(req, res.clone()); return res; };
const hit = (req) => caches.match(req);
const net = (req) => fetch(req).then((res) => put(req, res));
const strategies = {
  "cache-first": async (e) => (await hit(e.request)) ?? net(e.request),
  "network-first": (e) => net(e.request).catch(async (err) => { const old = await hit(e.request); if (old) return old; throw err; }),
  "stale-while-revalidate": async (e) => { const fresh = net(e.request); e.waitUntil(fresh.catch(() => {})); return (await hit(e.request)) ?? fresh; },
  "network-only": (e) => fetch(e.request),
  "cache-only": async (e) => (await hit(e.request)) ?? Response.error(),
};
self.addEventListener("install", (e) => e.waitUntil(caches.open("c").then((c) => c.add("/cache-only.txt"))));
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => { const s = strategies[new URL(e.request.url).pathname.slice(1, -4).replace("-cold", "")]; if (s) e.respondWith(s(e)); });`;
const NAMES = ["cache-first", "network-first", "stale-while-revalidate", "network-only", "cache-only"];
const LABEL = ["快取優先", "網路優先", "先舊後新", "只用網路", "只用快取"];

const files: Record<string, string> = { "index.html": '<!doctype html><script>navigator.serviceWorker.register("/sw.js")</script>', "sw.js": SW };
for (const n of NAMES) files[`${n}.txt`] = files[`${n}-cold.txt`] = "舊";
let asked: string[] = [];
await visitor(files, async ({ site, page }) => {
  await page.goto(site.url);
  await settled(page);
  await page.waitForFunction(() => navigator.serviceWorker.controller !== null);
  const get = async (name: string) => {
    asked = [];
    const got = await page.evaluate((u) => fetch(u).then((r) => r.text(), () => "失敗"), `/${name}.txt`);
    await page.waitForTimeout(60); // 讓背景更新跑完
    return `${got}${asked.length ? "＊" : ""}`;
  };
  const rows: string[][] = NAMES.map((_, i) => [LABEL[i]!]);
  for (const [i, n] of NAMES.entries()) rows[i]!.push(await get(n));
  for (const n of NAMES) site.put(`${n}.txt`, "新");
  for (const [i, n] of NAMES.entries()) rows[i]!.push(await get(n), await get(n));
  await site.close();
  for (const [i, n] of NAMES.entries()) rows[i]!.push(await get(n), await get(`${n}-cold`));
  console.log("策略｜第一次｜內容換新後｜再一次｜斷線｜斷線又沒看過（＊＝用到網路）");
  for (const r of rows) console.log(r.join("｜"));
  if (!rows.some((r) => r.includes("舊＊")) || rows.some((r) => r.length !== 6)) throw new Error("量測無效");
}, (p) => { if (p.endsWith(".txt")) asked.push(p); });
