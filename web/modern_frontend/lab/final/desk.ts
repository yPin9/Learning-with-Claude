// 情境用的工具：扣住請求、照順序放行、說出畫面現在的樣子。先後由腳本決定，不看時鐘；等待上限只決定多久放棄。
// 練習 E 的 fault.ts 在伺服器裡扣；這裡扣在瀏覽器與伺服器之間，所以伺服器怎麼寫都能測。
import type { Browser, BrowserContext, BrowserContextOptions, Locator, Page, Route } from "@playwright/test";
import { start, type Options, type Running } from "../server/api.ts";
import type { Seed } from "../server/data.ts";
import type { Booking } from "../shared/domain.ts";
import { everything } from "../ch35/budget.ts";
import type { Evidence, Release } from "./contract.ts";

export const [D2, D3, D4] = ["2026-12-02", "2026-12-03", "2026-12-04"] as const;
export const patience = { ms: 8000 };
export const pause = (ms: number): Promise<void> => new Promise((r) => setTimeout(r, ms));
export function need(ok: unknown, message: string): asserts ok { if (!ok) throw new Error(message); }

/** pass：照常。lost：後端做了，回應弄丟。數字：後端做了，但回來的是這個錯。refuse：後端沒做，閘道回一頁 HTML。 */
type Fate = "pass" | "lost" | "refuse" | number;
type Rule = { match: string; after: boolean; fate?: Fate };
export type Sent = { method: string; path: string; version: string | undefined; done: boolean; release: (fate?: Fate) => void };
const fits = (r: Sent, match: string) => { const [method = "", part = ""] = match.split(" "); return r.method === method && r.path.includes(part); };

export type Spot = { room: string; start: string; end: string } | null;
/** 在頁面裡執行：這筆預約現在畫在哪裡。 */
const SPOT = `(id) => { const b = [...document.querySelectorAll('.block[data-id="' + id + '"]')].find((e) => e.checkVisibility());
  return b ? { room: b.closest("[data-room]")?.dataset.room ?? "", start: b.dataset.start ?? "", end: b.dataset.end ?? "" } : null; }`;
// 每次 DOM 有改動就記下 #6 的位置。安全政策違規與執行到的注入也記在這裡。
const WATCH = `globalThis.__spot = ${SPOT}; globalThis.__trail = []; globalThis.__blocked = [];
new MutationObserver(() => { const s = JSON.stringify(__spot(6)); if (__trail.at(-1) !== s) __trail.push(s); }).observe(document, { subtree: true, childList: true, attributes: true });
document.addEventListener("securitypolicyviolation", (e) => __blocked.push(e.effectiveDirective + "：" + (e.sample || e.blockedURI)));`;
export const say = (s: Spot) => (s ? `${s.room} ${s.start}–${s.end}` : "不在畫面上");

export class Desk {
  page: Page; server: Running; errors: string[] = []; all: Sent[] = [];
  #rules: Rule[] = []; #taken = new Set<Sent>();
  constructor(page: Page, server: Running) { this.page = page; this.server = server; }

  async route(route: Route): Promise<void> {
    const q = route.request(), url = new URL(q.url());
    let release: (f?: Fate) => void = () => {};
    const gate = new Promise<Fate>((ok) => { release = (f = "pass") => ok(f); });
    const r: Sent = { method: q.method(), path: url.pathname + url.search, version: q.headers()["if-match"], done: false, release };
    this.all.push(r);
    const rule = this.#rules.find((x) => fits(r, x.match));
    if (rule?.fate !== undefined || !rule) release(rule?.fate);
    try {
      const early = rule?.after ? await route.fetch() : null; // 後端先做完，內容就此定案
      const fate = await gate;
      if (fate === "refuse") return await route.fulfill({ status: 502, contentType: "text/html", body: "<h1>Bad Gateway</h1>" });
      if (fate === "pass") return await (early ? route.fulfill({ response: early }) : route.continue());
      if (!early) await route.fetch();
      await (fate === "lost" ? route.abort() : route.fulfill({ status: fate, json: { code: "E-5000" } }));
    } catch { /* 頁面自己取消了這個請求，或情境已經結束 */ } finally { r.done = true; }
  }
  /** 從現在起扣住符合的請求；給了 fate 就不扣，直接照那個下場。after：後端先處理，只扣回應。 */
  hold(match: string, fate?: Fate, after = false): void {
    for (const r of this.all) if (fits(r, match)) this.#taken.add(r); // 之前送出的不算，不然 take() 會拿到早就結束的那一個
    this.#rules.unshift({ match, after, ...(fate !== undefined && { fate }) });
  }
  free(match?: string): void { this.#rules = match ? this.#rules.filter((r) => r.match !== match) : []; }
  async take(match: string): Promise<Sent> {
    const r = await this.until(`瀏覽器送出 ${match}`, () => this.all.find((x) => fits(x, match) && !this.#taken.has(x)));
    this.#taken.add(r);
    return r;
  }
  count(match: string): number { return this.all.filter((r) => fits(r, match)).length; }
  flush(): void { for (const r of this.all) r.release(); }

  /** 等到條件成立。等不到就說要什麼、現在怎樣。 */
  async until<T>(what: string, look: () => T | Promise<T>, now: () => string | Promise<string> = () => ""): Promise<NonNullable<T>> {
    for (const end = performance.now() + patience.ms; ; await pause(20)) {
      const v = await look();
      if (v) return v;
      if (performance.now() > end) { const s = await now(); throw new Error(`等不到：${what}${s && `。現在是：${s}`}`); }
    }
  }
  spot(id: number): Promise<Spot> { return this.page.evaluate(`__spot(${id})`); }
  at(what: string, id: number, room: string, start: string, end: string): Promise<boolean> {
    return this.until(what, async () => { const s = await this.spot(id); return s?.room === room && s.start === start && s.end === end; }, async () => say(await this.spot(id)));
  }
  trail(): Promise<string[]> { return this.page.evaluate("__trail"); }

  async open(path = "/", ...ids: number[]): Promise<void> {
    await this.page.goto(this.server.url + path);
    for (const id of ids) await this.until(`打開 ${path} 看到預約 #${id}`, () => this.spot(id));
  }
  live(): Promise<boolean> { return this.until("即時通知連上", () => this.server.live() > 0); }
  block(id: number): Locator { return this.page.locator(`.block[data-id="${id}"]`).filter({ visible: true }); }
  box(id: string): Locator { return this.page.locator(`#${id}`).filter({ visible: true }); }
  /** 打開調整的畫面：焦點放上去按 Enter，不用滑鼠。 */
  async adjust(id: number): Promise<void> {
    const handle = this.page.locator(`[data-adjust="${id}"]`).filter({ visible: true }).first();
    await this.until(`[data-adjust="${id}"] 出現`, () => handle.count());
    await handle.focus();
    await this.page.keyboard.press("Enter");
    await this.until("按 Enter 之後出現 #adjust", () => this.box("adjust").count());
  }
  async set(room: string, start: string, end: string): Promise<void> {
    await this.box("adjust-room").selectOption(room);
    await this.box("adjust-start").fill(start);
    await this.box("adjust-end").fill(end);
  }
  save(): Promise<void> { return this.box("adjust-save").click(); }
  /** 這個 id 現在寫著什麼。空的 <output> 沒有大小，所以不能先等它「看得到」。 */
  text(id: string): Promise<string> { return this.page.locator(`#${id}`).allInnerTexts().then((t) => t.join("").trim()); }
  message(): Promise<string> { return this.text("adjust-message"); }
  closed(what: string): Promise<boolean> { return this.until(`${what}，#adjust 要關掉`, async () => (await this.box("adjust").count()) === 0, async () => `還開著，寫著「${await this.message()}」`); }

  /** 抓著第一格，移動幾格、換到哪一間。分成好幾步，中間經過的地方才會收到事件。 */
  async drag(id: number, room: string, start: string, drop = true): Promise<void> {
    const from = await this.block(id).boundingBox(), to = await this.page.locator(`[data-room="${room}"] [data-start="${start}"]`).filter({ visible: true }).first().boundingBox();
    need(from && to, `找不到 #${id}，或 ${room} ${start} 沒有格子`);
    const { mouse } = this.page;
    await mouse.move(from.x + 8, from.y + from.height / 2);
    await mouse.down();
    await mouse.move(from.x + 20, from.y + from.height / 2 + 4, { steps: 3 });
    await mouse.move(to.x + 8, to.y + to.height / 2, { steps: 12 });
    await mouse.move(to.x + 9, to.y + to.height / 2);
    if (drop) await mouse.up();
  }

  async #call(user: string, method: string, path: string, body?: object): Promise<Booking> {
    const res = await fetch(`${this.server.url}${path}`, { method, headers: { "x-user": user }, ...(body && { body: JSON.stringify(body) }) });
    if (!res.ok) throw new Error(`腳本自己的請求失敗：${method} ${path} → ${res.status}`);
    return (await res.json()) as Booking; // 假後端照型別回
  }
  /** 怡君的帳號在另一台電腦上改了一筆。 */
  change(id: number, body: object): Promise<Booking> { return this.#call("yijun", "PATCH", `/api/bookings/${id}`, body); }
  cancel(id: number): Promise<Booking> { return this.#call("yijun", "DELETE", `/api/bookings/${id}`); }
  book(date: string, room: string, start: string, end: string): Promise<Booking> { return this.#call("azhe", "POST", "/api/bookings", { room, title: "面試", date, start, end }); }
  async rows(date: string = D2): Promise<Booking[]> { return (await (await fetch(`${this.server.url}/api/bookings?date=${date}`)).json()) as Booking[]; }
  async row(id: number, date: string = D2): Promise<Booking | undefined> { return (await this.rows(date)).find((b) => b.id === id); }
}

export type Setup = { seed?: Seed; context?: BrowserContextOptions; server?: Pick<Options, "latency"> };
/** 開一台後端和一個乾淨的瀏覽器環境，用的是要上線的檔案和政策。 */
export async function withDesk<T>(browser: Browser, r: Release, { seed = "normal", context: more, server: opts }: Setup, run: (d: Desk, context: BrowserContext) => Promise<T>): Promise<T> {
  const server = await start({ ...opts, publicDir: r.dir, seed, csp: r.csp, ...(r.handler && { handler: r.handler }) });
  const context = await browser.newContext({ locale: "zh-TW", timezoneId: "Asia/Taipei", viewport: { width: 1280, height: 900 }, serviceWorkers: "block", ...more });
  try {
    context.setDefaultTimeout(patience.ms);
    await context.addInitScript(WATCH);
    const page = await context.newPage(), d = new Desk(page, server);
    page.on("pageerror", (e) => d.errors.push(e.message.split("\n")[0]!)); // split 至少有一段
    await context.route(/\/api\/(bookings|rooms)/, (route) => d.route(route));
    try { return await run(d, context); } finally { d.flush(); }
  } finally { await context.close(); await server.close(); }
}

/** 跑一條證據。它要的是 tools/stage.ts 的舞台，這裡用同一份要上線的檔案搭一個。 */
export async function witness(browser: Browser, r: Release, e: Evidence): Promise<{ bad: boolean; detail: string }> {
  const server = await start({ ...e.opts?.server, publicDir: r.dir, csp: r.csp, ...(r.handler && { handler: r.handler }) });
  const context = await browser.newContext({ locale: "zh-TW", timezoneId: "Asia/Taipei", viewport: { width: 1280, height: 800 }, serviceWorkers: "block", ...e.opts?.context });
  try {
    context.setDefaultTimeout(patience.ms);
    const page = await context.newPage(), errors: string[] = [];
    page.on("pageerror", (x) => errors.push(x.message));
    page.on("console", (m) => { if (m.type() === "error" && !/Failed to load resource/.test(m.text())) errors.push(m.text()); });
    if (e.opts?.init) await page.addInitScript(e.opts.init);
    if (e.opts?.open !== null) await page.goto(server.url + (e.opts?.open ?? "/"), { waitUntil: "load" });
    const assets = everything(r.dir).map((f) => ({ ...f, bytes: 0 }));
    return await e.run({ page, browser, server, url: server.url, errors, built: { dir: r.dir, source: "", assets, ms: 0, cleanup: () => {} } });
  } finally { await context.close(); await server.close(); }
}
