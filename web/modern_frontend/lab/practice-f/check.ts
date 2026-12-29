// 檢查你的介紹頁。用法：node practice-f/check.ts practice-f/my-site
process.env.TZ = "Pacific/Honolulu"; // 伺服器故意放在別的時區；瀏覽器一個在台北、一個在洛杉磯
import "../ch31/env.ts";
import fs from "node:fs";
import path from "node:path";
import { gzipSync } from "node:zlib";
import type { Browser, BrowserContext, BrowserContextOptions, Page } from "@playwright/test";
import { tsc } from "../ch06/lens.ts";
import { sum, type File } from "../ch35/budget.ts";
import { start } from "../server/api.ts";
import { LAB } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { withBrowser } from "../tools/stage.ts";
import type { Input } from "./contract.ts";
import { demo } from "./data.ts";
import { openSite, siteDir } from "./open.ts";

export type Item = { name: string; ok: boolean; detail: string };
export const CEILING = 75; // kB，排程板首頁的上限（Ch 35）。給人看的介紹頁不該比它重
const HERE = import.meta.dirname, AXE = fs.readFileSync(path.join(LAB, "node_modules/axe-core/axe.min.js"), "utf8");
const pause = (ms: number) => new Promise((r) => setTimeout(r, ms));
function need(ok: unknown, message: string): asserts ok { if (!ok) throw new Error(message); }
const list = (xs: readonly string[]) => xs.join("、") || "沒有";

// ── 檢查用的資料 ───────────────────────────────────────
const SECRET = ["canary-title", "canary-owner", "canary-guest"], DB_ERROR = "canary-db-password";
function sample(): Input {
  const data = demo();
  return { ...data, bookings: data.bookings.map((b) => ({ ...b, title: SECRET[0]!, owner: SECRET[1]!, bookedFor: SECRET[2]! })) };
}
const run = (where: string) => `globalThis.hacked='${where}'`;
/** 行政同事在後台可能填出來的字，每一段都要原樣出現在畫面上。 */
const NASTY = {
  name: `大"><img src=x onerror="${run("name")}">間`,
  equipment: [`'><svg onload=${run("equipment")}>`],
  directions: "押金 $'500，$& 找總機",
  note: `</script><script>${run("note")}</script>`,
};
/** 一次放一組。這一段和上面的 </script> 放在同一頁會互相抵銷，兩個洞都測不到（實際發生過）。 */
const COMMENT = { note: "<!--<script>請走側門" };
const nasty = (patch: Partial<typeof NASTY>): Input => { const data = sample(); return { ...data, rooms: data.rooms.map((r) => (r.id === "tokyo" ? { ...r, ...patch } : r)) }; };

// ── 型別與決策紀錄 ─────────────────────────────────────
export function checkTypes(dir: string): string {
  const work = fs.mkdtempSync(path.join(HERE, "my-check-"));
  try {
    fs.writeFileSync(path.join(work, "tsconfig.json"), JSON.stringify({ extends: "../tsconfig.json", include: [`${path.relative(work, dir)}/**/*`], exclude: [] }));
    const { errors } = tsc(work);
    need(!errors.length, errors[0]?.text.split("\n")[0] ?? "");
  } finally { fs.rmSync(work, { recursive: true, force: true }); }
  const files = fs.readdirSync(dir, { recursive: true, encoding: "utf8" }).filter((f) => /\.tsx?$/.test(f));
  for (const f of files) {
    const n = fs.readFileSync(path.join(dir, f), "utf8").split("\n").findIndex((l) => /(:|<|\bas)\s*any\b|@ts-(ignore|expect-error|nocheck)/.test(l));
    need(n < 0, `${f} 第 ${n + 1} 行用 any 或 @ts- 註解消音`);
  }
  return `${files.length} 個檔案`;
}

const PAGES = ["排程板", "會議室介紹", "每週報表"];
export function decision(dir: string): { budget: number; words: number } {
  const file = path.join(dir, "DECISION.md");
  need(fs.existsSync(file), "沒有 DECISION.md");
  const text = fs.readFileSync(file, "utf8"), budget = Number(/預算[：:]\s*([\d.]+)\s*kB/i.exec(text)?.[1]);
  need(budget > 0, "找不到「預算：<數字> kB」");
  const parts = text.split(/^## /m).slice(1), body = text.split("\n").filter((l) => !/^#|預算[：:]/.test(l)).join("\n");
  for (const p of PAGES) {
    const part = parts.find((x) => x.split("\n")[0]!.includes(p));
    need(part, `沒有「## ${p}」這一節`);
    need(/推翻條件[：:]\s*[^\s_＿]/.test(part), `「${p}」沒有寫「推翻條件：」`);
  }
  const words = body.match(/\p{Script=Han}|[\p{L}\p{N}]+/gu)?.length ?? 0; // 一個中文字或一個英文單字各算一個
  need(words >= 150 && words <= 350, `內文 ${words} 字，要在 150 到 350 之間`);
  return { budget, words };
}

// ── 瀏覽器 ────────────────────────────────────────────
type View = { shown: string[]; text: Record<string, string>; typed: string | null; status: string };
/** 在頁面裡執行：使用者現在看得到什麼。 */
function look(): View {
  const seen = (e: Element) => e.checkVisibility({ visibilityProperty: true }) && e.getBoundingClientRect().height > 0;
  const cards = [...document.querySelectorAll("[data-room]")].filter(seen), id = (e: Element) => e.getAttribute("data-room") ?? "";
  return {
    shown: cards.map(id), text: Object.fromEntries(cards.map((c) => [id(c), c.textContent ?? ""])),
    typed: document.querySelector<HTMLInputElement>('input[name="people"]')?.value ?? null,
    status: [...document.querySelectorAll('output, [role="status"]')].filter(seen).map((e) => e.textContent?.trim()).join(""),
  };
}
const same = (a: readonly string[], b: readonly string[]) => a.join() === b.join();
const box = (page: Page) => page.locator('input[name="people"]');
/** 一直看到符合為止，機器忙的時候只會變慢，不會誤判。before 是每一輪先做的動作，間隔加倍，才不會一直打斷有防抖的寫法。 */
async function until(page: Page, want: readonly string[], message: string, before?: () => Promise<void>): Promise<View> {
  let v: View | undefined;
  for (const wait of [200, 400, 800, 1600, 3200]) {
    await before?.();
    for (const end = Date.now() + wait; ; await pause(20)) {
      v = await page.evaluate(look);
      if (same(v.shown, want)) return v;
      if (Date.now() > end) break;
    }
  }
  throw new Error(`${message}：應該看到 ${list(want)}，實際 ${list(v?.shown ?? [])}`);
}
/** 等到篩選能用。程式還沒接手時打的字可能被忽略，所以重打；「先打的字」另外有一項專門檢查。 */
async function ready(page: Page): Promise<View> {
  need(await box(page).count(), '找不到 <input name="people">');
  return until(page, ["tokyo"], "輸入 8 之後清單沒有跟著變", async () => { await box(page).fill(""); await box(page).fill("8"); });
}

export async function checkSite(dir: string, browser: Browser, only = ""): Promise<Item[]> {
  const out: Item[] = [];
  let data: () => Promise<Input> = async () => sample();
  const test = async (name: string, body: () => Promise<string | void> | string | void): Promise<void> => {
    if (!name.includes(only)) return;
    data = async () => sample();
    try { out.push({ name, ok: true, detail: (await body()) ?? "" }); }
    catch (e) { out.push({ name, ok: false, detail: (e as Error).message.split("\n")[0]!.slice(0, 220) }); }
  };
  await test("型別通過，沒有用 any 消音", () => checkTypes(dir));
  await test("決策紀錄：三種頁都有決定與推翻條件，內文 150 到 350 字", () => `${decision(dir).words} 字`);

  const load = () => data();
  /** 開一台伺服器。handler 沒接住的例外在這裡變成 400，不讓它洗版；不是檢查器故意丟的才印出來。 */
  const serve = async (mode: "production" | "development") => {
    const site = await openSite(dir, { mode, load });
    return start({ publicDir: site.publicDir, handler: async (req, res) => {
      try { return await site.handler(req, res); }
      catch (e) {
        if (!String(e).includes(DB_ERROR)) console.error(e);
        if (!res.headersSent) res.writeHead(400);
        res.end();
        return true;
      }
    } });
  };
  const server = await serve("production");
  const contexts: BrowserContext[] = [], contextOf = async (o: BrowserContextOptions) => { const c = await browser.newContext(o); c.setDefaultTimeout(8000); contexts.push(c); return c; };
  const taipei = await contextOf({ locale: "zh-TW", timezoneId: "Asia/Taipei", viewport: { width: 1280, height: 800 } });
  const far = await contextOf({ locale: "en-US", timezoneId: "America/Los_Angeles", viewport: { width: 400, height: 700 }, colorScheme: "dark", reducedMotion: "reduce" });
  const noJs = await contextOf({ locale: "zh-TW", javaScriptEnabled: false });
  const URL_ = `${server.url}/rooms`;
  /** 開一個分頁做一件事。errors 收主控台的錯誤與沒接住的例外。 */
  const visit = async <T,>(context: BrowserContext, url: string, body: (page: Page, errors: string[]) => Promise<T>): Promise<T> => {
    const page = await context.newPage(), errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message.split("\n")[0]!));
    page.on("console", (m) => { if (m.type() === "error" && !m.location().url.endsWith("/favicon.ico")) errors.push(m.text().split("\n")[0]!); });
    try { if (url) await page.goto(url); return await body(page, errors); }
    catch (e) { throw new Error((e as Error).message.split("\n")[0]! + (errors[0] && !(e as Error).message.includes(errors[0]) ? `（頁面的錯誤：${errors[0]}）` : "")); }
    finally { await page.close(); }
  };
  /** 拿原始 HTML。nonce 每次都該不同，比較之前先抹掉。 */
  const raw = async (query = ""): Promise<{ status: number; html: string }> => {
    const r = await fetch(URL_ + query), text = await r.text(), nonces = new Set([...(r.headers.get("content-security-policy") ?? "").matchAll(/'nonce-([^']+)'/g), ...text.matchAll(/\bnonce="([^"]+)"/g)].map((m) => m[1]!));
    return { status: r.status, html: [...nonces].reduce((s, n) => s.replaceAll(n, "NONCE"), text) };
  };

  try {
    await test("關掉 JavaScript 也讀得到全部內容", () => visit(noJs, URL_, async (page) => {
      const v = await page.evaluate(look), { rooms } = sample();
      const head = await page.evaluate(() => ({ lang: document.documentElement.lang, title: document.title, h1: document.querySelectorAll("h1").length, body: document.body.innerText }));
      need(same(v.shown, rooms.map((r) => r.id)), `[data-room] 看得到的要有 ${list(rooms.map((r) => r.id))}，實際 ${list(v.shown)}`);
      need(head.lang.startsWith("zh") && head.title && head.h1 === 1, `要有 lang、title 和剛好一個 h1（lang="${head.lang}"、title="${head.title}"、h1 ${head.h1} 個）`);
      need(head.body.includes("12月2日"), "找不到今天的日期「12月2日」");
      const busy: Record<string, string[]> = { taipei: ["16:30", "18:00"], tokyo: ["15:00"] };
      for (const r of rooms) for (const want of [r.name, String(r.capacity), ...r.equipment, r.directions, r.note, ...(busy[r.id] ?? [])]) need(v.text[r.id]!.includes(want), `${r.name} 少了「${want}」`);
      need(!v.text.taipei!.includes("10:00"), "Taipei 出現 10:00，那是明天的預約");
    }));
    await test("網址決定篩選：?people=8、99、看不懂的值", async () => {
      const all = ["taipei", "tokyo", "seoul"];
      for (const [q, want] of [["8", ["tokyo"]], ["6", ["taipei", "tokyo"]], ["99", []], ["abc", all], ["-3", all], ["", all]] as const) await visit(noJs, "", async (page) => {
        const res = await page.goto(`${URL_}?people=${q}`), v = await page.evaluate(look);
        need(res?.status() === 200 && same(v.shown, want), `?people=${q} 應該看到 ${list(want)}，實際 ${list(v.shown)}（HTTP ${res?.status()}）`);
        if (!want.length) need(v.status, "一間都沒有時，要在 <output> 或 role=\"status\" 裡說明");
        if (q === "8") need(v.typed === "8", "輸入框要顯示目前的篩選");
      });
    });
    await test("關掉 JavaScript 也能用表單篩選", () => visit(noJs, URL_, async (page) => {
      need(await box(page).count(), '找不到 <input name="people">');
      await box(page).fill("8");
      const button = page.locator('form:has(input[name="people"]) :is(button:not([type="button"]), input[type="submit"])');
      need(await button.count(), "表單裡沒有送出按鈕");
      await button.first().click();
      await page.waitForURL(/[?&]people=8\b/, { timeout: 5000 }).catch(() => { throw new Error(`送出之後網址是 ${page.url().replace(server.url, "")}`); });
      need(same((await page.evaluate(look)).shown, ["tokyo"]), "送出之後清單沒有篩選");
    }));
    await test("同一份資料每次產生相同的 HTML", async () => {
      const a = (await raw()).html, b = (await raw()).html, i = [...a].findIndex((c, n) => c !== b[n]);
      need(a === b, `從這裡開始不同：「${a.slice(Math.max(0, i - 25), i + 15)}」`);
    });
    await test("同時來的請求不會混在一起", async () => {
      const queries = ["?people=8", "?people=6", "", "?people=99"], alone: string[] = [];
      for (const q of queries) alone.push((await raw(q)).html);
      need(new Set(alone).size === queries.length, "不同的 people 應該得到不同的 HTML");
      let n = 0;
      data = async () => { await pause(10 + ((n++ * 7) % 4) * 25); return sample(); }; // 後到的可能先查完
      const together = await Promise.all([...queries, ...queries].map(async (q) => (await raw(q)).html));
      together.forEach((html, i) => need(html === alone[i % queries.length], `「/rooms${queries[i % queries.length]}」同時送出時，拿到的和單獨送出時不同`));
    });
    await test("資料庫壞掉：回 5xx 與看得懂的一頁，好了就恢復", async () => {
      data = async () => { throw new Error(DB_ERROR); };
      const bad = await visit(noJs, "", async (page) => { const r = await page.goto(URL_); return { status: r?.status() ?? 0, type: r?.headers()["content-type"] ?? "", html: await page.content(), text: await page.evaluate(() => document.body.innerText) }; });
      need(bad.status >= 500, `load() 丟例外時回了 ${bad.status}，handler 要自己接住`);
      need(bad.type.includes("text/html") && /\p{Script=Han}{4}/u.test(bad.text), "錯誤頁要是人看得懂的 HTML");
      need(!bad.html.includes(DB_ERROR), "錯誤頁洩漏了例外的內容");
      data = async () => sample();
      need((await raw()).status === 200, "資料庫恢復之後仍然打不開");
    });
    await test("主旨與人名沒有送到瀏覽器", () => visit(taipei, "", async (page) => {
      const seen: { where: string; text: Promise<string> }[] = [];
      page.on("response", (r) => seen.push({ where: new URL(r.url()).pathname, text: r.text().catch(() => "") }));
      await page.goto(URL_, { waitUntil: "networkidle" });
      if (await box(page).count()) await ready(page).catch(() => undefined); // 篩選壞掉由別項回報
      need(seen.length > 0 && (await seen[0]!.text).length > 0, "沒有收到任何回應");
      for (const s of seen) for (const word of SECRET) need(!(await s.text).includes(word), `${s.where} 的內容含有 ${word}`);
      return `看了 ${seen.length} 個回應`;
    }));
    await test("資料裡的 HTML 只會是文字", async () => {
      for (const patch of [NASTY, COMMENT]) {
        data = async () => nasty(patch);
        await visit(taipei, URL_, async (page) => {
          const verify = async (v: View, when: string) => {
            const hacked = await page.evaluate(() => (globalThis as { hacked?: string }).hacked);
            need(hacked === undefined, `${when}：資料裡的程式被執行了（${hacked}）`);
            for (const text of Object.values(patch).flat()) need(v.text.tokyo?.includes(text), `${when}：「${text}」沒有原樣顯示`);
          };
          await verify(await page.evaluate(look), "剛打開");
          await verify(await ready(page), "篩選之後");
        });
      }
    });
    await test("網址裡的 HTML 不會變成頁面的一部分", async () => {
      for (const text of [`"><script>${run("query")}</script>`, `</script><script>${run("query")}</script>`, `'><img src=x onerror=${run("query")}>`]) {
        const q = `?people=${encodeURIComponent(text)}&utm=${encodeURIComponent(text)}`, { status, html } = await raw(q);
        need(status === 200, `網址帶著「${text.slice(0, 20)}…」時回了 ${status}`);
        const v = await visit(taipei, URL_ + q, (page) => page.evaluate(() => ({ hacked: (globalThis as { hacked?: string }).hacked, rooms: document.querySelectorAll("[data-room]").length })));
        need(v.hacked === undefined && !html.includes(text), `網址裡的「${text.slice(0, 20)}…」原封不動寫進了 HTML`);
        need(v.rooms, "清單不見了");
      }
    });
    await test("地圖只接受 https 的網址", async () => {
      data = async () => { const d = sample(); d.rooms[0]!.mapUrl = ` JavaScript:${run("url")}`; d.rooms[2]!.mapUrl = "還沒填"; return d; };
      const links = await visit(taipei, URL_, (page) => page.evaluate(() => [...document.querySelectorAll("[data-room]")].map((c) => [...c.querySelectorAll("a")].map((a) => a.getAttribute("href") ?? "")))); // 依 taipei、tokyo、seoul 的順序
      need(links[1]?.includes("https://maps.example/tokyo"), "Tokyo 的地圖連結不見了");
      need(!links[0]?.length, `Taipei 的網址不是 https，卻輸出 href="${links[0]?.[0]}"`);
      need(!links[2]?.length, `Seoul 的地圖還沒填，卻輸出 href="${links[2]?.[0]}"`);
    });
    await test("打字就篩選：不重新載入、網址跟著變、重新整理結果相同", () => visit(taipei, URL_, async (page) => {
      await page.evaluate(() => { (globalThis as { sameDoc?: boolean }).sameDoc = true; });
      need((await ready(page)).status, "篩選之後，<output> 或 role=\"status\" 裡要說明有幾間");
      need(await page.evaluate(() => (globalThis as { sameDoc?: boolean }).sameDoc), "篩選時整頁重新載入了");
      await page.waitForURL(/[?&]people=8\b/, { timeout: 5000 }).catch(() => { throw new Error("網址沒有變成 ?people=8"); });
      await page.reload();
      const v = await until(page, ["tokyo"], "重新整理之後");
      need(v.typed === "8", `重新整理之後，輸入框是「${v.typed}」`);
      await box(page).fill(""); await until(page, ["taipei", "tokyo", "seoul"], "清空輸入框之後", async () => { await box(page).fill("8"); await box(page).fill(""); });
    }));
    await test("程式晚到：先打好的字有效，伺服器給的元素沿用", () => visit(taipei, "", async (page) => {
      const held: (() => void)[] = [];
      let hold = true;
      await page.route("**/*", (route) => { if (hold && route.request().resourceType() === "script") held.push(() => void route.continue()); else void route.continue(); });
      let parsed = false;
      page.once("domcontentloaded", () => { parsed = true; });
      await page.goto(URL_, { waitUntil: "commit" });
      for (let i = 0; i < 400 && !parsed && !held.length; i++) await pause(20); // 內嵌的程式沒有東西可以攔，解析完就往下走
      need(parsed ? await box(page).count() : await box(page).waitFor({ timeout: 5000 }).then(() => true, () => false), '找不到 <input name="people">');
      await page.evaluate(() => { (globalThis as { first?: (Element | null)[] }).first = [document.querySelector("h1"), document.querySelector('input[name="people"]')]; });
      await box(page).fill("8");
      hold = false; for (const go of held) go();
      const late = await until(page, ["tokyo"], "程式到達之前打的 8 沒有生效").catch((e: Error) => e);
      need(await page.evaluate(() => (globalThis as { first?: (Element | null)[] }).first?.every((e) => e?.isConnected)), "標題或輸入框被換成新的元素，伺服器的 HTML 等於白做");
      if (late instanceof Error) throw late;
      need(late.typed === "8", `程式到達之後，輸入框變成「${late.typed}」`);
      return held.length ? `攔住 ${held.length} 個腳本` : "程式內嵌在 HTML，沒有晚到的問題";
    }));
    await test("水合零警告：開發版與正式版、台北與洛杉磯", async () => {
      const second = await serve("development");
      try {
        for (const [version, base] of [["開發版", second.url], ["正式版", server.url]] as const) for (const [where, context] of [["台北", taipei], ["洛杉磯、窄螢幕、深色", far]] as const) await visit(context, "", async (page, errors) => {
          const code: Promise<string>[] = [];
          page.on("response", (r) => { if (r.request().resourceType() === "script") code.push(r.text().catch(() => "")); });
          await page.goto(`${base}/rooms`);
          const fail = () => need(!errors.length, `${version}、${where}：${errors[0]}`);
          fail(); await ready(page); fail();
          const js = (await Promise.all(code)).join("\n");
          if (version === "開發版") need(!js.includes("Minified React error") || js.includes("A tree hydrated but some attributes"), "mode 是 development，瀏覽器卻拿到正式版的 React，不一致時不會有警告");
        });
      } finally { await second.close(); }
    });
    await test("axe 沒有 WCAG 問題", () => visit(taipei, URL_, async (page) => {
      await page.evaluate(AXE);
      const r = await page.evaluate(async () => {
        const { violations, passes } = await (globalThis as unknown as { axe: { run: (o: object) => Promise<{ violations: { id: string; nodes: { html: string }[] }[]; passes: unknown[] }> } }).axe.run({ runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] });
        return { bad: violations.map((x) => `${x.id} ${x.nodes[0]?.html.slice(0, 80)}`), passes: passes.length };
      });
      need(r.passes > 5, "axe 幾乎沒有檢查到東西"); need(!r.bad.length, list(r.bad));
    }));
    await test("JavaScript 在預算內，而且預算貼著現況", async () => {
      const { budget } = decision(dir), { files, html } = await measure(taipei, URL_), now = sum(files), inline = sum(files.filter((f) => f.name === "內嵌"));
      const say = `${now.toFixed(1)} kB（檔案 ${(now - inline).toFixed(1)}、內嵌 ${inline.toFixed(1)}；HTML ${html.toFixed(1)}）`;
      need(now > 0, "沒有量到任何 JavaScript。網頁要能不重新載入就篩選，這個 0 不可信");
      need(now <= budget, `${say}，超過你訂的 ${budget} kB`);
      need(now <= CEILING, `${say}，超過排程板首頁的上限 ${CEILING} kB`);
      need(budget <= now * 1.2 + 1, `${say}，上限卻訂 ${budget} kB。多出來的空間會在沒人注意時被用掉`);
      return `${say}，上限 ${budget}`;
    });
  } finally {
    for (const c of contexts) await c.close();
    await server.close();
  }
  return out;
}

/** 打開頁面、什麼都不按，會下載多少 JavaScript。Ch 35 的 budget.ts 讀磁碟上的 index.html，這一頁沒有那個檔案，所以改看網路。 */
async function measure(context: BrowserContext, url: string): Promise<{ files: File[]; html: number }> {
  const page = await context.newPage(), wait: Promise<File>[] = [];
  try {
    page.on("response", (r) => { if (r.request().resourceType() === "script") wait.push(r.body().then((b) => ({ name: new URL(r.url()).pathname, gzip: gzipSync(b).length }))); });
    const res = await page.goto(url, { waitUntil: "networkidle" });
    const html = Buffer.from(await res!.body()); // goto 成功就一定有回應
    const inline = await page.evaluate((s) => [...new DOMParser().parseFromString(s, "text/html").querySelectorAll("script:not([src])")].map((e) => e.textContent).join("\n"), html.toString("utf8"));
    return { files: [...(await Promise.all(wait)), ...(inline ? [{ name: "內嵌", gzip: gzipSync(inline).length }] : [])], html: gzipSync(html).length / 1000 };
  } finally { await page.close(); }
}

if (import.meta.main) {
  const dir = siteDir(process.argv[2]);
  for (const i of await withBrowser((b) => checkSite(dir, b, process.argv[3]))) check(i.name, i.ok, i.detail);
  finish();
}
