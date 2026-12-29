// 檢查你的排程板。用法：node practice-a/check.ts practice-a/my-board
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import type { Browser, Page } from "@playwright/test";
import { check, finish } from "../tools/check.ts";
import { withBrowser } from "../tools/stage.ts";
import { serve } from "./serve.ts";
import type { State } from "./starter/state.ts";

export type Item = { name: string; ok: boolean; detail: string };
const pause = (ms: number) => new Promise((r) => setTimeout(r, ms));

function freeze<T>(v: T): T {
  if (typeof v === "object" && v !== null) { Object.freeze(v); for (const x of Object.values(v)) freeze(x); }
  return v;
}

// ── 純函式：直接在 Node 裡呼叫 render，這裡沒有 document ─────────────
async function pure(dir: string): Promise<Item[]> {
  const out: Item[] = [], file = pathToFileURL(path.resolve(dir, "render.ts")).href;
  const { render } = (await import(file)) as { render: (s: State) => unknown };
  const base = (): State => freeze({
    date: "2026-12-02", query: "", picked: null, status: "ready",
    rooms: [{ id: "tokyo", name: "Tokyo", capacity: 12, equipment: [] }, { id: "seoul", name: "Seoul", capacity: 4, equipment: [] }],
    bookings: [{ id: 5, room: "tokyo", title: "專案週報", date: "2026-12-02", start: "15:00", end: "16:00", owner: "zhiming", bookedFor: null, version: 1 }],
  });
  const text = (s: State) => JSON.stringify(render(s));
  let first = "";
  try {
    first = text(base());
    text(freeze({ ...base(), date: "2026-12-09", query: "x" })); // 中間插一次別的，抓「偷偷記住上一次」
    const again = text(base());
    out.push({ name: "render 是純函式：凍住 state、沒有 document，兩次結果相同", ok: first === again && first.length > 2, detail: first === again ? "" : "兩次結果不同" });
  } catch (e) { return [{ name: "render 是純函式：凍住 state、沒有 document，兩次結果相同", ok: false, detail: (e as Error).message }]; }
  const changes: Partial<State>[] = [{ date: "2026-12-03" }, { query: "seo" }, { picked: { room: "seoul", start: "09:30" } }, { status: "loading" }, { status: "failed" }, { bookings: [] }];
  const same = changes.filter((c) => text(freeze({ ...base(), ...c })) === first).map((c) => Object.keys(c)[0]);
  out.push({ name: "state 的每個欄位都會影響 render 的結果", ok: same.length === 0, detail: same.length ? `改了沒反應：${same.join("、")}` : "" });
  return out;
}

// ── 行為：真的瀏覽器、真的鍵盤 ──────────────────────────────────
export async function checkBoard(dir: string, browser: Browser): Promise<Item[]> {
  const out = await pure(dir);
  let latency: (p: string) => number = () => 0, broken = false;
  const server = await serve(dir, {
    latency: (_, p) => latency(p),
    handler: (req, res) => {
      if (!broken || !req.url?.startsWith("/api/bookings")) return false;
      res.writeHead(500, { "content-type": "application/json" }); res.end('{"code":"E-5000"}');
      return true;
    },
  });
  const large = await serve(dir, { seed: "large" });
  // 時區故意設在洛杉磯：日期少一天的寫法會在這裡露出來。
  const context = await browser.newContext({ locale: "zh-TW", timezoneId: "America/Los_Angeles", viewport: { width: 1280, height: 800 } });
  context.setDefaultTimeout(2000);
  const errors: string[] = [], aborted: string[] = [];
  const open = async (url: string): Promise<Page> => {
    const page = await context.newPage();
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("requestfailed", (r) => { if (r.failure()?.errorText.includes("ERR_ABORTED")) aborted.push(r.url()); });
    await page.goto(url, { waitUntil: "load" });
    return page;
  };
  const test = async (name: string, run: () => Promise<[boolean, string]>): Promise<void> => {
    try { const [ok, detail] = await run(); out.push({ name, ok, detail: ok ? "" : detail }); }
    catch (e) { out.push({ name, ok: false, detail: (e as Error).message.split("\n")[0]!.slice(0, 90) }); }
  };
  const blocks = (p: Page) => p.locator(".block").evaluateAll((l) => l.map((b) => (b as HTMLElement).dataset.id).join(","));
  const rows = (p: Page) => p.locator("[data-room]").evaluateAll((l) => l.map((r) => (r as HTMLElement).dataset.room).join(","));
  const focused = (p: Page) => p.evaluate(() => { const e = document.activeElement as HTMLElement | null; return e?.id || e?.dataset.start || e?.tagName || ""; });
  const has = (p: Page, id: number) => p.locator(`.block[data-id="${id}"]`).waitFor();
  let shared: Page | undefined; // 重新載入比每項開一個分頁省得多
  const fresh = async (): Promise<Page> => {
    latency = () => 0; broken = false;
    if (shared) await shared.goto(server.page, { waitUntil: "load" }); else shared = await open(server.page);
    await has(shared, 5);
    return shared;
  };
  const slot = (p: Page, room: string, start: string) => p.locator(`[data-room="${room}"] button.slot[data-start="${start}"]`);
  /** 主執行緒上活著的監聽器數，包含 addEventListener 與 onclick；先回收，免得算到已經丟掉的節點。 */
  const listeners = async (p: Page): Promise<number> => {
    const cdp = await context.newCDPSession(p);
    await cdp.send("Performance.enable");
    await cdp.send("HeapProfiler.collectGarbage");
    const { metrics } = await cdp.send("Performance.getMetrics");
    const n = metrics.find((m) => m.name === "JSEventListeners")?.value;
    if (n === undefined) throw new Error("量不到監聽器數量");
    return n;
  };
  try {
    await test("第一次打開：三間會議室、兩筆預約", async () => { const p = await fresh(); const got = `${await rows(p)}｜${await blocks(p)}`; return [got === "taipei,tokyo,seoul｜6,5" || got === "taipei,tokyo,seoul｜5,6", got]; });
    // 連第一個畫面都沒有的話，後面每一項都會等到逾時，先停在這裡。
    if (!out.at(-1)!.ok) { out.push({ name: "其餘的瀏覽器檢查", ok: false, detail: "還沒跑，先讓上一項通過" }); return out; }
    await test("人在洛杉磯，日期仍是 12月2日", async () => { const p = await fresh(); const t = await p.locator("#date").innerText(); return [t.includes("12月2日") && (await p.locator("#date").getAttribute("data-date")) === "2026-12-02", t]; });
    await test("按「後一天」，換成 12 月 3 日的預約", async () => { const p = await fresh(); await p.locator("#next").click(); await has(p, 1); const got = `${await p.locator("#date").getAttribute("data-date")} ${await blocks(p)}`; return [/^2026-12-03 (1,2|2,1)$/.test(got), got]; });
    await test("讀取中：不把舊預約掛在新日期底下，格子不能按", async () => {
      const p = await fresh(); latency = () => 400;
      await p.locator("#next").click(); await pause(120);
      const got = { 日期: await p.locator("#date").getAttribute("data-date"), 預約: await blocks(p), 狀態: await p.locator("#status").innerText(), 可按: await p.locator("button.slot:enabled").count() };
      return [got.日期 === "2026-12-03" && got.預約 === "" && got.狀態.includes("讀取") && got.可按 === 0, JSON.stringify(got)];
    });
    await test("連按兩次「後一天」，慢的舊回應不會蓋掉新的", async () => {
      const p = await fresh(); aborted.length = 0; latency = (u) => (u.includes("2026-12-03") ? 450 : 20);
      await p.locator("#next").click(); await p.locator("#next").click(); await has(p, 3); await pause(600);
      const got = `${await p.locator("#date").getAttribute("data-date")} ${await blocks(p)}`;
      return [/^2026-12-04 (3,4|4,3)$/.test(got), got];
    });
    await test("舊請求真的取消了，而且沒有顯示成失敗", async () => {
      const p = await fresh(); aborted.length = 0; latency = () => 250;
      await p.locator("#next").click(); await pause(60); await p.locator("#next").click(); await pause(60);
      const status = await p.locator("#status").innerText(), n = aborted.filter((u) => u.includes("2026-12-03")).length;
      return [n > 0 && status.includes("讀取"), `取消 ${n} 個，畫面寫「${status}」`];
    });
    await test("搜尋：連續打字不中斷，焦點留在搜尋框", async () => { const p = await fresh(); await p.locator("#query").click(); await p.keyboard.type("to"); const got = `「${await p.locator("#query").inputValue()}」焦點在 ${await focused(p)}，列出 ${await rows(p)}`; return [got === "「to」焦點在 query，列出 tokyo", got]; });
    await test("搜尋：在中間補字，游標不會跳走", async () => { const p = await fresh(); await p.locator("#query").click(); await p.keyboard.type("tyo"); await p.keyboard.press("Home"); await p.keyboard.press("ArrowRight"); await p.keyboard.type("ok"); const v = await p.locator("#query").inputValue(); return [v === "tokyo", `得到「${v}」`]; });
    await test("搜尋：注音組字到一半不會被打斷", async () => {
      const p = await fresh(); await p.locator("#query").click();
      const cdp = await context.newCDPSession(p);
      await p.evaluate(() => { const log = ((globalThis as { __ime?: string[] }).__ime = []) as string[]; for (const t of ["compositionstart", "compositionend"]) document.addEventListener(t, () => log.push(t.slice(11)), true); });
      for (const text of ["ㄊ", "ㄊㄞ"]) await cdp.send("Input.imeSetComposition", { text, selectionStart: text.length, selectionEnd: text.length });
      await cdp.send("Input.insertText", { text: "台" });
      const v = await p.locator("#query").inputValue(), log = await p.evaluate(() => (globalThis as { __ime?: string[] }).__ime!.join("→"));
      return [v === "台" && log === "start→end", `得到「${v}」，組字過程 ${log}`];
    });
    await test("換日之後，搜尋條件還在、還有效", async () => { const p = await fresh(); await p.locator("#query").fill("to"); await p.locator("#next").click(); await has(p, 2); const got = `「${await p.locator("#query").inputValue()}」${await rows(p)}`; return [got === "「to」tokyo", got]; });
    await test("沒有符合的會議室時，畫面有說", async () => { const p = await fresh(); await p.locator("#query").fill("zzz"); const got = await p.locator("#status").innerText(); return [got.includes("沒有") && (await rows(p)) === "", `狀態「${got}」`]; });
    await test("用鍵盤選時段：只有一格標記，焦點留在原處", async () => {
      const p = await fresh(); await slot(p, "taipei", "09:00").click(); await slot(p, "tokyo", "09:30").focus(); await p.keyboard.press("Enter");
      const on = await p.locator(".slot.on").evaluateAll((l) => l.map((e) => `${(e.closest("[data-room]") as HTMLElement).dataset.room} ${(e as HTMLElement).dataset.start} ${e.getAttribute("aria-pressed")}`).join("、"));
      const got = `標記 ${on}；焦點在 ${await focused(p)}；寫著「${await p.locator("#picked").innerText()}」`;
      return [on === "tokyo 09:30 true" && (await focused(p)) === "09:30" && /Tokyo.*09:30/.test(got), got];
    });
    await test("選時段時，板子上沒有節點被換掉", async () => {
      const p = await fresh();
      await p.evaluate(() => { const g = globalThis as { __n?: number }; g.__n = 0; new MutationObserver((l) => { for (const m of l) if ((m.target as Element).closest?.("#board, #app")) g.__n! += [...m.addedNodes, ...m.removedNodes].reduce((n, x) => n + (x instanceof Element ? 1 + x.querySelectorAll("*").length : 0), 0); }).observe(document.body, { childList: true, subtree: true }); });
      await slot(p, "tokyo", "09:30").click(); await p.locator(".slot.on").waitFor();
      const n = await p.evaluate(() => (globalThis as { __n?: number }).__n!);
      return [n === 0, `增減了 ${n} 個元素`];
    });
    await test("被預約佔住的時段不能選，前後相鄰的可以", async () => { const p = await fresh(); const got = await Promise.all(["14:30", "15:00", "15:30", "16:00"].map((t) => slot(p, "tokyo", t).isEnabled())); return [got.join() === "true,false,false,true", `14:30–16:00 可按：${got.join()}`]; });
    await test("換日之後，選取會清掉", async () => { const p = await fresh(); await slot(p, "seoul", "10:00").click(); await p.locator(".slot.on").waitFor(); await p.locator("#next").click(); await has(p, 1); const n = await p.locator(".slot.on").count(), t = await p.locator("#picked").innerText(); return [n === 0 && t === "", `還有 ${n} 格標記，寫著「${t}」`]; });
    await test("事件委派：監聽器不隨會議室變多，換日也不增加", async () => {
      const p = await open(server.page); await has(p, 5);
      const small = await listeners(p);
      for (const id of [1, 3]) { await p.locator("#next").click(); await has(p, id); }
      const after = await listeners(p), q = await open(large.page);
      await q.locator('[data-room="r60"] .slot').first().waitFor();
      const big = await listeners(q);
      return [small > 0 && after <= small && big <= small, `3 間 ${small} 個，換兩天後 ${after} 個，60 間 ${big} 個`];
    });
    await test("預約主旨裡的 HTML 只會顯示成文字", async () => {
      const title = '<img src=x onerror="document.title=\'中招\'">&lt;';
      const r = await fetch(`${server.url}/api/bookings`, { method: "POST", body: JSON.stringify({ room: "seoul", title, date: "2026-12-05", start: "09:00", end: "12:00" }) });
      if (r.status !== 201) throw new Error(`準備資料失敗：${r.status}`);
      const { id } = (await r.json()) as { id: number }, p = await fresh();
      for (const next of [1, 3, id]) { await p.locator("#next").click(); await has(p, next); }
      const text = await p.locator(".block").first().innerText();
      return [text === title && (await p.locator("#app img").count()) === 0 && (await p.title()) !== "中招", `畫面上是「${text}」`];
    });
    await test("後端回 500：說讀不到，按「再試一次」會好", async () => {
      const p = await fresh(); broken = true; await p.locator("#next").click(); await p.locator("#retry").waitFor();
      const said = await p.locator("#status").innerText(); broken = false; await p.locator("#retry").click(); await has(p, 1);
      return [said.includes("讀不到") && (await p.locator("#retry").count()) === 0, `狀態「${said}」`];
    });
    out.push({ name: "過程中沒有未處理的錯誤", ok: errors.length === 0, detail: errors[0] ?? "" });
  } finally { await context.close(); await Promise.all([server.close(), large.close()]); }
  return out;
}

if (import.meta.main) {
  const dir = process.argv[2] ?? "practice-a/my-board";
  if (!fs.existsSync(path.join(dir, "render.ts"))) {
    console.error(`找不到 ${dir}/render.ts。先執行：cp -R practice-a/starter practice-a/my-board`);
    process.exit(2);
  }
  for (const i of await withBrowser((b) => checkBoard(dir, b))) check(i.name, i.ok, i.detail);
  finish();
}
