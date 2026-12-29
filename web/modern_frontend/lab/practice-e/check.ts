// 檢查你的資料層。用法：node practice-e/check.ts practice-e/my-board
import type { Browser, Locator, Page } from "@playwright/test";
import type { Seed } from "../server/data.ts";
import { check, finish } from "../tools/check.ts";
import { withBrowser } from "../tools/stage.ts";
import { buildBoard, rootOf, typesOf } from "./board.ts";
import { Backend, patience, pause, until } from "./fault.ts";

export type Item = { name: string; ok: boolean; detail: string };
type Snap = { date: string; ids: number[]; slots: number; busy: boolean; state: string; connection: string; message: string };
const [D2, D3, D4, D5] = ["2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05"] as const;

/** 在頁面裡執行：現在看得到什麼。藏起來的不算（Suspense 會把舊內容留在頁面上但藏著）。 */
function look(): Snap {
  const seen = (s: string) => [...document.querySelectorAll<HTMLElement>(s)].filter((e) => e.checkVisibility());
  const text = (s: string) => seen(s).map((e) => e.textContent.trim()).join("");
  return {
    date: seen("#date")[0]?.dataset.date ?? "", ids: [...new Set(seen(".block[data-id], #mine li[data-id]").map((e) => Number(e.dataset.id)))].sort((a, b) => a - b),
    slots: seen(".slot").filter((e) => !e.matches(":disabled, [aria-disabled='true']")).length, busy: seen("[aria-busy='true']").length > 0,
    state: text("#board-state"), connection: text("#connection"), message: text("#mine-message"),
  };
}
// 每次 DOM 有改動就記一筆。React 一次提交改完才輪到它，所以記到的是「提交後的畫面」，比人眼看到的更多。
const RECORD = `const look = ${look}; globalThis.__log = []; globalThis.__look = look;
new MutationObserver(() => { const s = look(), last = __log.at(-1); if (JSON.stringify(s) !== JSON.stringify(last)) __log.push(s); })
  .observe(document, { subtree: true, childList: true, characterData: true, attributes: true });`;
const day = (d: string) => (d ? `12/${Number(d.slice(8))}` : "（沒有日期）");
const say = (s: Snap) => `標題 ${day(s.date)}，預約 ${s.ids.map((i) => `#${i}`).join(" ") || "沒有"}，可以按的空格 ${s.slots} 個${s.busy ? "，標示讀取中" : ""}${s.state ? `，板子說「${s.state}」` : ""}${s.connection ? `，連線說「${s.connection}」` : ""}${s.message ? `，清單說「${s.message}」` : ""}`;

class Desk {
  page: Page; b: Backend;
  constructor(page: Page, b: Backend) { this.page = page; this.b = b; }
  now(): Promise<Snap> { return this.page.evaluate("__look()"); }
  log(): Promise<Snap[]> { return this.page.evaluate("__log"); }
  async mark(): Promise<number> { return (await this.log()).length; }
  /** 等到畫面符合，等不到就說出現在的樣子。 */
  async want(what: string, ok: (s: Snap) => boolean, ms = 6000): Promise<Snap> {
    let s = await this.now();
    for (const end = performance.now() + ms * patience.times; !ok(s); s = await this.now()) {
      if (performance.now() > end) throw new Error(`${what}。現在是：${say(s)}`);
      await pause(15);
    }
    return s;
  }
  /** 從某一刻起，每一次畫面更新都要符合。 */
  async always(what: string, from: number, ok: (s: Snap) => boolean): Promise<void> {
    const seen = [...(await this.log()).slice(from), await this.now()], bad = seen.find((s) => !ok(s));
    if (bad) throw new Error(`${what}。曾經出現：${say(bad)}`);
  }
  /** 打開頁面，等到第一天的資料與即時通知都好了。 */
  async open(page = this.page): Promise<void> {
    await page.goto(this.b.server.url);
    await until("一開始的兩筆預約", () => page.locator(".block").count().then((n) => n === 2));
    await until("即時通知連上", () => this.b.server.live() > 0);
    await this.b.quiet();
  }
  async go(where: "前一天" | "後一天", date: string, ...ids: number[]): Promise<void> {
    await this.page.getByRole("button", { name: where }).click();
    await this.want(`換到 ${day(date)} 要看到 ${ids.map((i) => `#${i}`).join(" ")}`, (s) => s.date === date && ids.every((i) => s.ids.includes(i)));
    await this.b.quiet();
  }
  mine(id: number): Locator { return this.page.locator(`#mine li[data-id="${id}"]`); }
  cancel(id: number): Promise<void> { return this.mine(id).locator(".cancel").click(); }
  undo(): Locator { return this.page.locator("#mine-message .undo"); }
  /** 取消成功之後，等「復原」出現。 */
  offered(why: string): Promise<Snap> { return this.want(`${why}，要給「復原」`, (s) => s.message.includes("復原")); }
}

type Scenario = { name: string; seed?: Seed; run: (d: Desk, b: Backend) => Promise<void> };
const has = (id: number) => (s: Snap) => s.ids.includes(id);
export const SCENARIOS: Scenario[] = [
  { name: "快按三次「後一天」：前進三天，沒讀到之前說清楚", async run(d, b) {
    await d.open();
    b.hold("GET 2026-12"); // 每一天都扣住
    await d.page.locator("#title").fill("面談");
    const from = await d.mark(), next = d.page.getByRole("button", { name: "後一天" });
    for (let i = 0; i < 3; i++) await next.click();
    const last = await b.take(`GET ${D5}`, 3000).catch(async () => { throw new Error(`按了三次，卻沒有去問 12/5。現在是：${say(await d.now())}`); });
    const s = await d.now(), moved = s.date === D5 && s.ids.length === 0 && s.slots === 0, stayed = s.date === D2 && s.ids.join() === "5,6";
    if (!s.busy || !(moved || stayed)) throw new Error(`還沒讀到 12/5 時，要標示讀取中，而且不能畫出可以按的空格。現在是：${say(s)}`);
    if ((await d.page.locator("#title").inputValue({ timeout: 500 })) !== "面談" || !(await d.page.locator("#title").isVisible())) throw new Error("等待的時候，訂房表單不見了，或打到一半的字不見了");
    await d.always("還沒讀到的日子，不能畫成空著", from, (x) => x.date === D2 || (x.slots === 0 && x.busy));
    last.release(); // 最後問的最先到
    await d.want("12/5 的回應到了，整天空著，要能按", (x) => x.date === D5 && !x.busy && x.slots > 0);
    b.free("GET 2026-12"); b.flush(); await b.quiet(); // 舊的這時才到
    await d.want("舊的回應晚到，不能改變畫面", (x) => x.date === D5 && x.ids.length === 0 && x.slots > 0, 1000);
  } },
  { name: "回到看過的日子：同一次更新就換好，背景再更新", async run(d, b) {
    await d.open(); await d.go("後一天", D3, 1, 2);
    b.hold(`GET ${D2}`);
    const from = await d.mark();
    await d.page.getByRole("button", { name: "前一天" }).click();
    await d.want("後端還沒回應，看過的 12/2 也要直接出現", (s) => s.date === D2 && s.ids.join() === "5,6" && s.slots > 0, 1500);
    await d.always("回到 12/2 的過程不能閃一下空白或讀取中", from, (s) => s.date !== D2 || (s.ids.join() === "5,6" && s.slots > 0));
    b.free(`GET ${D2}`); b.flush(); await d.go("後一天", D3, 1, 2);
    const away = await b.book(D2, "17:00"), here = await b.book(D3, "17:00"); // 先改別天，再改眼前這天
    await d.want("別人在 12/3 訂了一筆", has(here)); await b.quiet();
    await d.go("前一天", D2, away);
  } },
  { name: "離開就取消：沒人要的讀取要停掉，回來時重新問", async run(d, b) {
    await d.open(); b.hold(`GET ${D3}`);
    const next = d.page.getByRole("button", { name: "後一天" });
    await next.click();
    const r = await b.take(`GET ${D3}`);
    await next.click();
    await until("離開 12/3 之後，瀏覽器取消那個請求", () => r.left, 3000);
    await d.want("取消不是失敗，12/4 要正常", (s) => s.date === D4 && s.ids.join() === "3,4" && s.state === "" && s.message === "");
    b.free(`GET ${D3}`); b.flush(); await d.go("前一天", D3, 1, 2);
  } },
  { name: "別人改了看得到：不漏最後一次、不洗版、不動正在打的字", async run(d, b) {
    await d.open();
    const note = d.mine(6).locator("input");
    await note.fill("帶投影片"); // 填完焦點留在這裡
    await d.want("別人訂了 17:00", has(await b.book(D2, "17:00")));
    if ((await note.inputValue()) !== "帶投影片" || !(await note.evaluate((e) => e === document.activeElement))) throw new Error("清單更新之後，打到一半的備註或焦點不見了");
    await b.quiet();
    b.hold(`GET ${D2}`, "回程");
    await b.book(D2, "18:00"); await b.take(`GET ${D2}`); // 這份清單已經定案，還在路上
    const late = await b.book(D2, "19:00"); await pause(150);
    b.free(`GET ${D2}`); b.flush();
    await d.want("重抓途中又有人訂了 19:00", has(late)); await pause(700); await b.quiet();
    const before = b.count("GET"), change = (await b.rows(D2)).find((x) => x.id === 5)!; // 種子資料裡一定有
    for (let i = 0; i < 40; i++) b.server.push({ type: "updated", booking: change });
    await d.want("一次來了 40 則通知，最後一則是有人訂了 16:00", has(await b.book(D2, "16:00"))); await pause(700); await b.quiet();
    const n = b.count("GET") - before;
    if (n > 5) throw new Error(`41 則幾乎同時到的通知，重抓了 ${n} 次，上限是 5 次`);
  } },
  { name: "斷線：每個分頁都說出來，連回來要補上漏掉的", async run(d, b) {
    const other = new Desk(await d.page.context().newPage(), b), both = [d, other];
    await d.open(); await d.open(other.page);
    for (const x of both) await x.want("連著的時候不該說斷線", (s) => s.connection === "");
    b.down = true; b.server.dropLive();
    for (const [i, x] of both.entries()) await x.want(`斷線 6 秒內，第 ${i + 1} 個分頁的 #connection 要說出來`, (s) => s.connection !== "");
    const missed = await b.book(D2, "17:00");
    await until("斷線之後有再試著連", () => b.tried > 0);
    b.down = false;
    for (const [i, x] of both.entries()) await x.want(`恢復之後，第 ${i + 1} 個分頁要撤掉斷線標示，並補上斷線期間的預約`, (s) => s.connection === "" && s.ids.includes(missed), 15_000);
  } },
  { name: "取消：馬上消失，失敗只退回失敗的那一筆", async run(d, b) {
    await d.open(); await d.go("後一天", D3, 1, 2);
    b.hold("DELETE");
    await d.cancel(1); await d.want("後端還沒回應，#1 就要先消失", (s) => !s.ids.includes(1), 1500);
    await d.cancel(2); await d.want("#2 也一樣", (s) => !s.ids.includes(2), 1500);
    const from = await d.mark();
    await b.book(D3, "12:00"); await pause(600); // 有別的變動，清單會重抓，後端那邊兩筆都還在
    await d.always("還沒有結果之前，重抓不能讓它們跑回來", from, (s) => !s.ids.includes(1) && !s.ids.includes(2));
    b.hold("DELETE /api/bookings/1", "去程", 500); (await b.take("DELETE /api/bookings/1")).release(500);
    await d.want("#1 失敗了，要回來並說明是哪一筆", (s) => s.ids.includes(1) && s.message.includes("週會"));
    (await b.take("DELETE /api/bookings/2")).release(); await d.offered("#2 取消成功"); await b.quiet();
    await d.always("#2 自始至終沒有失敗，不能跟著 #1 一起退回", from, (s) => !s.ids.includes(2));
    b.free("DELETE /api/bookings/1"); b.free("DELETE");
    const again = await d.mark();
    await d.page.context().setOffline(true); await d.cancel(1);
    await until("離線時取消：先消失，再回來，並且說沒有成功", async () => (await d.log()).slice(again).some((s) => !s.ids.includes(1)) && has(1)(await d.now()) && (await d.now()).message.includes("週會"), 8000);
    await d.page.context().setOffline(false);
  } },
  { name: "取消成功但沒收到回應：不說謊，也不閃回來", async run(d, b) {
    await d.open();
    b.hold(`GET ${D2}`, "回程"); await b.book(D2, "17:00");
    const old = await b.take(`GET ${D2}`); // 這份清單裡還有 #6
    b.hold("DELETE", "去程", "lost");
    await d.cancel(6); await d.want("按下取消", (s) => !s.ids.includes(6), 1500);
    const from = await d.mark();
    await until("後端刪掉 #6", async () => !(await b.rows(D2)).some((x) => x.id === 6));
    old.release(); await pause(200); b.free(`GET ${D2}`); b.flush();
    await d.offered("後端其實取消了，去問清楚之後");
    await b.quiet(); await d.always("取消之前送出的舊清單晚到，不能讓 #6 跑回來", from, (s) => !s.ids.includes(6));
    b.free("DELETE"); await d.go("後一天", D3, 1, 2);
    b.hold("GET", "去程", 503); await d.cancel(2); await d.want("按下取消", (s) => !s.ids.includes(2), 1500);
    const then = await d.mark();
    await d.want("取消成功，只是之後的重抓失敗", (s) => s.message.includes("客戶簡報"), 8000); await pause(200);
    await d.always("後端已經說取消了，重抓失敗不能讓 #2 跑回來", then, (s) => !s.ids.includes(2));
  } },
  { name: "復原：連按兩下也只訂回一筆，被人訂走就說出來", async run(d, b) {
    const ours = async () => (await b.rows(D2)).filter((x) => x.title === "供應商來訪");
    await d.open(); await d.cancel(6); await d.offered("取消成功"); await d.undo().dblclick();
    const back = await until("後端有訂回來的那一筆", async () => (await ours())[0]);
    b.dates.set(back.id, D2);
    if (back.start !== "16:30" || back.end !== "18:00" || back.bookedFor !== "淑芬") throw new Error(`訂回來的和原本的不一樣：${back.start}–${back.end}，替誰訂是「${back.bookedFor ?? "空的"}」`);
    await d.want("訂回來的要出現在畫面上，也不再提復原", (s) => s.ids.includes(back.id) && s.message === ""); await b.quiet();
    if ((await ours()).length !== 1) throw new Error("訂回來兩筆");
    await d.cancel(back.id); await d.offered("再取消一次"); await b.quiet();
    const taken = await b.book(D2, "17:00", "taipei");
    await d.want("別人訂走了", has(taken));
    if (await d.undo().isVisible()) await d.undo().click(); // 先一步把按鈕收掉也可以
    await d.want("訂不回來時，要說出是哪個時段被佔走（17:00）", (s) => s.message.includes("17:00") && !s.message.includes("復原"));
    if ((await ours()).length) throw new Error("時段已經是別人的，後端卻多了一筆");
  } },
  { name: "E-4120：別人先改過，兩邊都給看，照選的做", async run(d, b) {
    const box = (id: string) => d.page.locator(`#${id}`), row = async (id: number) => (await b.rows(D3)).find((x) => x.id === id)!; // 這個情境不刪資料
    const edit = async (id: number, field: string, value: string) => { await d.page.locator(`.block[data-id="${id}"]`).click(); await box(`edit-${field}`).fill(value); };
    const saves = async (version: string, how: string) => { const r = await b.take("PATCH"); if (r.version !== version) throw new Error(`${how}，If-Match 應該是 ${version}，送出的是 ${r.version ?? "沒有帶"}`); };
    await d.open(); await d.go("後一天", D3, 1, 2);
    await edit(2, "end", "17:00"); // 怡君看到的是 14:00–16:00，版本 1
    await b.change(2, { start: "15:00" });
    await until("對話框開著，後面的清單也要更新成 15:00–16:00", async () => (await d.mine(2).innerText()).includes("15:00–16:00"));
    if ((await box("edit-end").inputValue()) !== "17:00") throw new Error("清單更新時，把正在填的結束時間蓋掉了");
    await box("edit-save").click(); await saves("1", "怡君是看著版本 1 改的");
    await box("clash").waitFor().catch(() => { throw new Error("後端回了 E-4120，畫面沒有出現 #clash"); });
    const both = await box("clash").innerText();
    if (!both.includes("15:00–16:00") || !both.includes("14:00–17:00")) throw new Error(`要同時看得到後端現在的 15:00–16:00，和自己要的 14:00–17:00。現在寫的是「${both.replaceAll("\n", " ")}」`);
    await b.change(2, { title: "季度簡報" }); // 還在考慮，又被改一次
    await box("keep-mine").click(); await saves("2", "選「用我的修改」時看到的是版本 2");
    await until("又被改過，要再問一次", async () => (await box("clash").innerText()).includes("季度簡報"));
    await box("keep-mine").click(); await saves("3", "第二次選的時候看到的是版本 3");
    await box("edit").waitFor({ state: "hidden" });
    const end = await row(2), got = `${end.start}–${end.end}「${end.title}」`;
    if (got !== "14:00–17:00「季度簡報」") throw new Error(`怡君只改了時段，沒動主旨，結果應該是 14:00–17:00「季度簡報」，得到 ${got}`);
    await edit(2, "title", "甲"); await b.change(2, { title: "乙" }); await box("edit-save").click(); await box("clash").waitFor();
    const n = b.count("PATCH"); await box("take-theirs").click(); await box("edit").waitFor({ state: "hidden" });
    await until("選「留下現在的」之後看到「乙」", async () => (await d.mine(2).innerText()).includes("乙"));
    if (b.count("PATCH") !== n) throw new Error("選了「留下現在的」，卻又送出一次修改");
    b.hold("PATCH", "去程", "lost"); await edit(1, "end", "11:30"); await box("edit-save").click(); // 改到了，但回應弄丟
    await until("沒收到回應時，要在 #edit-message 說明", async () => !(await box("edit").isVisible()) || (await box("edit-message").innerText()) !== "");
    b.free("PATCH"); if (await box("edit").isVisible()) await box("edit-save").click();
    await until("上次其實改到了，再按一次儲存要當成功", async () => { if (await box("clash").isVisible()) throw new Error("沒有別人改過，卻拿自己剛改的內容來問要用哪一個"); return !(await box("edit").isVisible()); });
    if ((await row(1)).end !== "11:30") throw new Error("說儲存好了，後端卻沒有改到");
  } },
  { name: "壞資料與讀取失敗：說出來，能再試，舊的先留著", seed: "dirty", async run(d, b) {
    const retry = d.page.locator("#retry").filter({ visible: true });
    await d.open(); await d.page.getByRole("button", { name: "後一天" }).click(); // 12/3 有一筆 start 是 null
    await d.want("有一筆看不懂：要嘛畫出其餘的並寫出少了「1 筆」，要嘛整天當成讀不到", (s) => s.date === D3 && !s.busy && (s.slots > 0 ? s.ids.join() === "1,2" && /1\s*筆/.test(s.state) : s.state !== ""));
    b.hold(`GET ${D4}`, "去程", 502); await d.page.getByRole("button", { name: "後一天" }).click(); // 中間的伺服器回了一頁 HTML
    await d.want("讀不到 12/4：要說出來，而且不能畫成空著", (s) => s.date === D4 && !s.busy && s.slots === 0 && s.state !== "", 10_000);
    b.free(`GET ${D4}`); await retry.click(); await d.want("按「再試一次」之後讀到了", (s) => s.ids.join() === "3,4" && s.state === ""); await b.quiet();
    b.hold(`GET ${D4}`, "去程", 503); const added = await b.book(D4, "16:00");
    await d.want("手上有舊的，重抓失敗：舊的留著，並說可能過期", (s) => s.ids.join() === "3,4" && s.slots > 0 && s.state !== "", 10_000);
    b.free(`GET ${D4}`); await retry.click(); await d.want("再試一次，補上新的", (s) => s.ids.includes(added) && s.state === "");
  } },
];

/** only：只跑名稱裡有這幾個字的情境，給 teeth.ts 省時間用。 */
export async function checkBoard(root: string, browser: Browser, only = ""): Promise<Item[]> {
  const built = await buildBoard(root), chosen = SCENARIOS.filter((s) => s.name.includes(only)), items = new Map<string, Item>();
  const mixed = new Set<string>(), errors = new Set<string>(); let snaps = 0, address = "";
  const one = async ({ name, seed = "normal", run }: Scenario) => {
    const b = await Backend.open(built.dir, seed), context = await browser.newContext({ locale: "zh-TW", timezoneId: "Asia/Taipei", viewport: { width: 1280, height: 900 } });
    context.setDefaultTimeout(6000 * patience.times);
    try {
      await context.addInitScript(RECORD);
      const page = await context.newPage(), d = new Desk(page, b);
      page.on("pageerror", (e) => errors.add(e.message.split("\n")[0]!)); // split 至少有一段
      page.on("console", (m) => { if (m.type() === "error" && !/Failed to load resource|EventSource/.test(m.text())) errors.add(m.text().split("\n")[0]!.slice(0, 160)); });
      let detail = ""; const t = performance.now();
      try { await run(d, b); } catch (e) { detail = (e as Error).message.split("\n")[0]!; } // Playwright 與這裡丟的都是 Error
      if (process.env.TIMES) console.log(Math.round(performance.now() - t), name.slice(0, 8));
      items.set(name, { name, ok: !detail, detail });
      const log = await d.log().catch(() => []);
      snaps += log.length;
      for (const s of log) for (const id of s.ids) if ((b.dates.get(id) ?? s.date) !== s.date) mixed.add(say(s));
      if (name === SCENARIOS[0]!.name) { await page.goto(`${b.server.url}/?date=2027-02-30`); address = (await d.want("打開不存在的日子", (s) => s.date !== "")).date; }
    } finally { await context.close(); await b.close(); }
  };
  try {
    const jobs = [...chosen];
    await Promise.all(Array.from({ length: 4 }, async () => { for (let j = jobs.shift(); j; j = jobs.shift()) await one(j); }));
  } finally { built.cleanup(); }
  const out = chosen.map((s) => items.get(s.name)!); // 每一個都跑過了
  out.push({ name: "全程：標題和預約永遠是同一天", ok: snaps > 0 && mixed.size === 0, detail: snaps ? ([...mixed][0] ?? "") : "一次都沒有看到畫面" });
  out.push({ name: "全程：主控台沒有錯誤", ok: errors.size === 0, detail: [...errors][0] ?? "" });
  if (address) out.push({ name: "起點沒有被弄壞：網址寫 2027-02-30 會回到今天", ok: address === D2, detail: address });
  return out;
}

if (import.meta.main) {
  const { root, cleanup } = rootOf(process.argv[2]);
  if (process.argv.includes("--hurry")) patience.times = 0.5; // 早一點放棄，給 run.sh 用
  try {
    const types = typesOf(root);
    check("型別檢查通過", types.ok, types.ok ? "" : types.output.split("\n")[0]);
    for (const i of await withBrowser((browser) => checkBoard(root, browser))) check(i.name, i.ok, i.ok ? "" : i.detail);
  } finally { cleanup(); }
  finish();
}
