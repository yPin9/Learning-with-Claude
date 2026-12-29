// 檢查你的選單。用法：node practice-d/check.ts practice-d/my-picker
import fs from "node:fs";
import path from "node:path";
import type { Browser, CDPSession, Page } from "@playwright/test";
import { tsc } from "../ch06/lens.ts";
import { start } from "../server/api.ts";
import { LAB } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { withBrowser } from "../tools/stage.ts";
import { buildPicker, pickerFile } from "./build.ts";

export type Item = { name: string; ok: boolean; detail: string };
const HERE = import.meta.dirname, AXE = fs.readFileSync(path.join(LAB, "node_modules/axe-core/axe.min.js"), "utf8");
const pause = (ms: number) => new Promise((r) => setTimeout(r, ms));

// ── 型別 ──────────────────────────────────────────────
export function checkTypes(file: string): Item[] {
  const out: Item[] = [], add = (name: string, ok: boolean, detail = "") => out.push({ name, ok, detail });
  const lines = fs.readFileSync(path.join(HERE, "calls.tsx"), "utf8").split("\n");
  const work = fs.mkdtempSync(path.join(HERE, "my-check-")), calls = path.join(work, "calls.tsx");
  try {
    const rel = path.relative(work, file).split(path.sep).join("/");
    fs.writeFileSync(calls, lines.join("\n").replace('"CLIENT"', JSON.stringify(rel)).replaceAll('"../ch08', '"../../ch08').replaceAll('"../shared', '"../../shared'));
    fs.copyFileSync(path.join(HERE, "src/vite-env.d.ts"), path.join(work, "env.d.ts")); // 讓你可以匯入自己的 .css
    fs.writeFileSync(path.join(work, "tsconfig.json"), JSON.stringify({ extends: "../../tsconfig.base.json", files: ["calls.tsx", "env.d.ts"] }));
    const { errors } = tsc(work), at = (e: { file: string }) => path.resolve(LAB, e.file);
    const own = errors.filter((e) => at(e) !== calls), red = errors.filter((e) => at(e) === calls);
    add("Picker.tsx 本身沒有型別錯誤", own.length === 0, own[0]?.text.split("\n")[0]);
    const marked = lines.flatMap((l, i) => { const why = /\/\/ 要紅：(.+)$/.exec(l)?.[1]; return why ? [{ line: i + 1, why }] : []; });
    if (marked.length !== 6) throw new Error(`calls.tsx 應該有 6 行要紅，讀到 ${marked.length} 行`);
    const loose = marked.filter((m) => !red.some((e) => e.line === m.line));
    add("用錯的六種寫法都編不過", loose.length === 0, loose.map((m) => m.why).join("；"));
    const extra = red.filter((e) => !marked.some((m) => m.line === e.line));
    add("正確的寫法編得過，選到的型別就是選項的型別", extra.length === 0, extra[0]?.text.split("\n")[0]);
    const mute = fs.readFileSync(file, "utf8").split("\n").findIndex((l) => /(:|<|as)\s*any\b|@ts-(ignore|expect-error|nocheck)/.test(l));
    add("沒有用 any 或 @ts- 註解消音", mute < 0, mute < 0 ? "" : `第 ${mute + 1} 行`);
  } finally { fs.rmSync(work, { recursive: true, force: true }); }
  return out;
}

// ── 行為 ──────────────────────────────────────────────
type Snap = {
  text: string; caret: number | null; open: boolean; focus: boolean; at: string | null; options: string[]; status: string;
  log: (string | null)[]; submits: number; broken: string[];
};
/** 在頁面裡執行：讀出選單現在的樣子，順便核對任何時刻都該成立的規則。 */
function look(label: string): Snap {
  const seen = (e: Element) => e.checkVisibility({ visibilityProperty: true }) && e.getBoundingClientRect().height > 0;
  const input = [...document.querySelectorAll<HTMLInputElement>('[role="combobox"]')].find((e) => e.labels?.[0]?.textContent?.includes(label) || e.getAttribute("aria-label") === label || document.getElementById(e.getAttribute("aria-labelledby") ?? "")?.textContent?.includes(label));
  if (!input) throw new Error(`找不到名稱是「${label}」的 combobox`);
  const lists = [...document.querySelectorAll('[role="listbox"]')].filter(seen), options = lists.flatMap((l) => [...l.querySelectorAll('[role="option"]')].filter(seen));
  const name = (e: Element) => /^\s*(Room \d+|Taipei|Tokyo|Seoul|Osaka)/.exec(e.textContent ?? "")?.[1] ?? e.textContent ?? "";
  const open = input.getAttribute("aria-expanded") === "true", ref = input.getAttribute("aria-activedescendant") || null, target = ref ? document.getElementById(ref) : null;
  const picked = options.filter((o) => o.getAttribute("aria-selected") === "true"), broken: string[] = [];
  if (open !== options.length > 0) broken.push(`aria-expanded 說${open ? "開" : "關"}，畫面上有 ${options.length} 個選項`);
  if (open && !lists.includes(document.getElementById(input.getAttribute("aria-controls") ?? "") as Element)) broken.push("aria-controls 沒有指到清單"); // 找不到就是 null，includes 會回 false
  if (ref && !(target && options.includes(target))) broken.push(`aria-activedescendant 指到不存在或看不見的東西（${ref}）`);
  if (picked.length !== (target ? 1 : 0) || (target && picked[0] !== target)) broken.push(`目前在「${target ? name(target) : "無"}」，aria-selected 標的是「${picked.map(name).join("、") || "無"}」`);
  const status = input.closest(".picker")?.querySelector('output, [role="status"], [aria-live="polite"]');
  return {
    text: input.value, caret: input.selectionStart, open, focus: document.activeElement === input, at: target ? name(target) : null, options: options.map(name),
    status: status?.textContent?.trim() ?? "（沒有朗讀區域）", log: [...globalThis.__log], submits: globalThis.__submits, broken,
  };
}

class Desk {
  page: Page; cdp: CDPSession; label: string; broken: string[] = []; looks = 0;
  constructor(page: Page, cdp: CDPSession, label: string) { this.page = page; this.cdp = cdp; this.label = label; }
  /** 看一眼現在的樣子；連 combobox 都沒有就直接失敗，不用等。 */
  async now(): Promise<Snap> { const s = await this.page.evaluate(look, this.label); this.looks++; this.broken.push(...s.broken); return s; }
  /** 等到這幾項都符合。允許慢一點（例如朗讀故意延後），所以邊等邊看，最多 0.8 秒。 */
  async want(when: string, expected: Partial<Snap>): Promise<Snap> {
    const keys = Object.keys(expected) as (keyof Snap)[], end = Date.now() + 800; // 來自型別已知的物件
    for (;;) {
      const s = await this.page.evaluate(look, this.label), bad = keys.filter((k) => JSON.stringify(s[k]) !== JSON.stringify(expected[k]));
      if (!bad.length) { this.looks++; this.broken.push(...s.broken); return s; }
      if (Date.now() > end) throw new Error(`${when}：${bad.map((k) => `${WORDS[k]}要 ${JSON.stringify(expected[k])}，得到 ${JSON.stringify(s[k])}`).join("；")}`);
      await pause(15);
    }
  }
  /** 等一段時間，確認這幾項「沒有」變。 */
  async still(when: string, expected: Partial<Snap>): Promise<Snap> { await pause(120); return this.want(when, expected); }
  async keys(...names: string[]): Promise<void> { for (const k of names) await this.page.keyboard.press(k); }
  type(text: string): Promise<void> { return this.page.keyboard.type(text); }
  async focus(): Promise<void> { await this.now(); await this.page.getByRole("combobox", { name: this.label, exact: true }).focus(); }
  /** 模擬組字：發出和輸入法相同的事件，但不是真的輸入法。 */
  async compose(...steps: string[]): Promise<void> { for (const text of steps) await this.cdp.send("Input.imeSetComposition", { text, selectionStart: text.length, selectionEnd: text.length }); }
  commit(text: string): Promise<unknown> { return this.cdp.send("Input.insertText", { text }); }
  /** 輸入法吃掉的按鍵：keyCode 是 229。組字中送，isComposing 會是 true；定字之後送，就是 Safari 的順序。 */
  async imeKey(key: string): Promise<void> { for (const type of ["rawKeyDown", "keyUp"] as const) await this.cdp.send("Input.dispatchKeyEvent", { type, key, code: key, windowsVirtualKeyCode: 229 }); }
  /** 確認模擬真的送出了想要的事件，否則「沒有誤觸發」是假的。 */
  async sent(want: string, count: number): Promise<void> {
    const got = await this.page.evaluate(() => (globalThis as { __keys?: string[] }).__keys ?? []), hit = got.slice(-count).filter((x) => x === want).length;
    if (hit !== count) throw new Error(`模擬失效：要 ${count} 個「${want}」，收到 ${got.slice(-count).join("、") || "沒有"}`);
  }
}
const WORDS: Record<keyof Snap, string> = { text: "輸入框", caret: "游標", open: "清單開著", focus: "焦點在輸入框", at: "停在", options: "選項", status: "朗讀區域", log: "onChange 收到", submits: "表單送出次數", broken: "" };

/** only：只跑名稱裡有這幾個字的項目，給 teeth.ts 省時間用。 */
export async function checkPicker(file: string, browser: Browser, only = ""): Promise<Item[]> {
  const built = await buildPicker(file), server = await start({ publicDir: built.dir }), out: Item[] = [], errors = new Set<string>(), broken = new Set<string>(); let looks = 0;
  const context = await browser.newContext({ locale: "zh-TW", viewport: { width: 900, height: 700 } });
  context.setDefaultTimeout(1500);
  const page = await context.newPage(), cdp = await context.newCDPSession(page);
  await page.addInitScript(() => { const keys: string[] = ((globalThis as { __keys?: string[] }).__keys = []); addEventListener("keydown", (e) => keys.push(`${e.isComposing} ${e.keyCode}`), true); });
  page.on("pageerror", (e) => errors.add(e.message.split("\n")[0]!));
  page.on("console", (m) => { if (m.type() === "error" && !/Failed to load resource/.test(m.text())) errors.add(m.text().split("\n")[0]!.slice(0, 160)); });
  async function test(name: string, kase: string, run: (d: Desk) => Promise<void>, label = "會議室"): Promise<void> {
    if (!name.includes(only)) return;
    const d = new Desk(page, cdp, label);
    try {
      await page.goto(`${server.url}/?case=${kase}`);
      await page.locator("h1").waitFor();
      await run(d);
      out.push({ name, ok: true, detail: "" });
    } catch (e) { out.push({ name, ok: false, detail: (e as Error).message.split("\n")[0]!.replace(/^page\.evaluate: Error: /, "") }); }
    looks += d.looks;
    for (const b of d.broken) broken.add(`${name}：${b}`);
  }
  const ALL = ["Taipei", "Tokyo", "Seoul"];
  try {
    await test("一開始：有名稱、收起來、Tab 只停一次，得到焦點不會自己打開", "form", async (d) => {
      const s = await d.want("剛打開頁面", { open: false, text: "", options: [], log: [] });
      if (s.status.startsWith("（沒有")) throw new Error("清單打開之前，朗讀區域就要在頁面上");
      await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
      await d.keys("Tab"); await d.still("按一次 Tab", { focus: true, open: false });
      await d.keys("Tab"); if ((await page.evaluate(() => document.activeElement?.id)) !== "title") throw new Error("再按一次 Tab 應該到「主旨」，中間多停了一站");
    });
    await test("↓ 打開並停在第一項、↑ 停在最後一項，焦點不離開輸入框", "form", async (d) => {
      await d.focus(); await d.keys("ArrowDown"); await d.want("按 ↓", { open: true, at: "Taipei", focus: true, options: ALL, log: [] });
      await d.keys("ArrowDown"); await d.want("再按 ↓", { at: "Tokyo" }); await d.keys("ArrowUp"); await d.want("按 ↑", { at: "Taipei" });
      await d.keys("Escape", "ArrowUp"); await d.want("收起來再按 ↑", { open: true, at: "Seoul" });
      await d.keys("ArrowDown"); await pause(40); const { at } = await d.now(); // APG 允許三種：停住、回到輸入框、繞回第一項
      if (at !== "Seoul" && at !== null && at !== "Taipei") throw new Error(`最後一項再按 ↓，跑到了 ${at}`);
    });
    await test("Alt＋↓ 只打開，Alt＋↑ 收起來", "form", async (d) => { await d.focus(); await d.keys("Alt+ArrowDown"); await d.want("Alt＋↓", { open: true, at: null }); await d.keys("Alt+ArrowUp"); await d.want("Alt＋↑", { open: false, text: "", log: [] }); });
    await test("Enter 選取：游標在字尾、清單收起、不送出表單；定案後的 Enter 才送出", "form", async (d) => {
      await d.focus(); await d.keys("ArrowDown", "ArrowDown", "Enter"); await d.want("選 Tokyo", { text: "Tokyo", caret: 5, open: false, focus: true, log: ["tokyo"], submits: 0 });
      await d.keys("Home"); for (let i = 0; i < 3 && (await d.now()).at !== "Tokyo"; i++) { await d.keys("ArrowDown"); await pause(30); } // 重新打開時從第一項或從選過的那項開始都可以
      await d.keys("Enter"); await d.want("游標在最前面，再選一次 Tokyo", { text: "Tokyo", caret: 5, submits: 0 });
      await d.keys("Enter"); await d.want("收起來之後按 Enter", { submits: 1 });
    });
    await test("Enter 沒有停在任何一項：只收起來，不替人選；字還沒定案時不送出", "form", async (d) => {
      await d.focus(); await d.type("tok"); await d.want("打 tok", { options: ["Tokyo"], at: null }); await d.keys("Enter"); await d.still("按 Enter", { open: false, log: [], submits: 0 });
      await d.keys("Enter"); await d.still("字還是 tok，再按 Enter", { log: [], submits: 0 });
    });
    await test("Esc 只收清單；收起來之後的 Esc 留給外面的對話框", "dialog", async (d) => {
      await d.focus(); await d.keys("ArrowDown", "Escape"); await pause(60);
      const open = () => page.evaluate(() => document.querySelector("dialog")?.open);
      if (!(await open())) throw new Error("第一次 Esc 把整個對話框關掉了");
      await d.want("第一次 Esc", { open: false, focus: true, log: [] });
      await d.keys("Escape"); await pause(60); if (await open()) throw new Error("清單已經收起來，Esc 卻被攔下，對話框關不掉");
    });
    await test("←、→、Home、End 屬於文字：移動游標，不再停在選項上", "form", async (d) => {
      await d.focus(); await d.type("ta"); await d.want("打 ta", { options: ["Taipei"] });
      for (const [key, caret] of [["Home", 0], ["End", 2], ["ArrowLeft", 1], ["ArrowRight", 2]] as const) { // 前一輪的結尾就是下一輪的起點
        await d.keys("ArrowDown"); await d.want(`按 ${key} 之前`, { at: "Taipei" }); await d.keys(key); await d.want(`按 ${key}`, { caret, at: null, open: true, text: "ta" });
      }
      await d.keys("ArrowDown"); await d.type("i"); await d.want("停在選項上時繼續打字", { text: "tai", at: null, options: ["Taipei"] });
    });
    await test("Tab 選取停著的那一項，焦點往下走", "form", async (d) => { await d.focus(); await d.keys("ArrowDown", "ArrowDown", "Tab"); await d.want("按 Tab", { text: "Tokyo", open: false, focus: false, log: ["tokyo"] }); });
    await test("離開時把字定下來：不完整就還原、完整名稱就選、清空就是不選", "default", async (d) => {
      await d.want("預設值", { text: "Tokyo", log: [] }); await d.focus();
      await d.keys("ControlOrMeta+a"); await d.type("seo"); await d.keys("Tab"); await d.still("打 seo 就離開", { text: "Tokyo", open: false, log: [] });
      await d.focus(); await d.keys("ControlOrMeta+a"); await d.type("seoul"); await d.keys("Tab"); await d.want("打完整的 seoul 再離開", { text: "Seoul", log: ["seoul"] });
      await d.focus(); await d.keys("ControlOrMeta+a", "Backspace", "Tab"); await d.want("清空再離開", { text: "", log: ["seoul", null] });
    });
    await test("篩選：不分大小寫與全形半形，也比對設備；打字途中不回報", "form", async (d) => {
      await d.focus(); await d.type("TO"); await d.want("打 TO", { options: ["Tokyo"], open: true });
      for (const [text, options] of [["ｔａｉ", ["Taipei"]], ["視訊", ["Tokyo"]], ["e", ["Taipei", "Seoul"]]] as const) { await d.keys("ControlOrMeta+a"); await d.commit(text); await d.want(`打「${text}」`, { options: [...options], log: [] }); }
    });
    await test("選好之後重新打開，看得到全部選項", "default", async (d) => { await d.focus(); await d.keys("Alt+ArrowDown"); await d.want("已經選了 Tokyo", { options: ALL, text: "Tokyo" }); });
    await test("朗讀區域：打字報結果數，按方向鍵不吵，元素沒有被換掉", "form", async (d) => {
      const mark = () => page.evaluate(() => { const e = document.querySelector<HTMLElement>('.picker output, .picker [role="status"], .picker [aria-live="polite"]'); if (!e) throw new Error("清單打開之前，頁面上沒有朗讀區域"); const old = e.dataset.mark; e.dataset.mark = "1"; return old; });
      await mark(); await d.focus(); await d.type("e"); await d.want("打 e", { status: "2 間" }); await d.keys("ArrowDown", "ArrowDown"); await d.still("按兩次 ↓", { status: "2 間" });
      await d.keys("End"); await d.type("o"); await d.want("打 eo", { status: "1 間" });
      if ((await mark()) !== "1") throw new Error("朗讀區域是新的元素，原本那個被換掉了");
    });
    await test("沒有符合的：不留空的清單，畫面上說出來", "form", async (d) => {
      await d.focus(); await d.type("zzz"); await d.want("打 zzz", { open: false, options: [], status: "沒有符合的會議室" });
      if (!(await page.getByText("沒有符合的會議室").first().isVisible())) throw new Error("這句話看不見，只有報讀軟體知道");
    });
    await test("組字中：不篩選、不朗讀，↓ Enter Esc 都屬於輸入法；定字後才篩選", "form", async (d) => {
      await d.focus(); await d.keys("Alt+ArrowDown"); await d.want("打開", { status: "3 間" });
      await d.compose("ㄕ", "ㄕˋ"); await d.still("組到「ㄕˋ」", { text: "ㄕˋ", options: ALL, status: "3 間", at: null });
      for (const key of ["ArrowDown", "Enter"]) await d.imeKey(key);
      await d.sent("true 229", 2);
      await d.still("組字中按 ↓ 再按 Enter", { text: "ㄕˋ", at: null, log: [], submits: 0, open: true }); await d.imeKey("Escape"); await d.still("組字中按 Esc", { open: true });
      await d.compose("視訊"); await d.commit("視訊"); await d.want("定字「視訊」", { text: "視訊", options: ["Tokyo"], status: "1 間", log: [] });
    });
    await test("組字剛結束的那一下 Enter（Safari 的順序）不算數", "form", async (d) => { await d.focus(); await d.compose("ㄕˋ", "視訊"); await d.commit("視訊"); await d.imeKey("Enter"); await d.sent("false 229", 1); await d.still("定字之後才來的 Enter", { text: "視訊", options: ["Tokyo"], open: true, log: [], submits: 0 }); });
    await test("滑鼠：點選項、按鈕開關、點外面收起來", "form", async (d) => {
      const toggle = page.getByRole("button", { name: "顯示全部會議室" });
      if (!(await toggle.count())) throw new Error("找不到名稱是「顯示全部會議室」的按鈕（名稱要用 texts.toggle）");
      await toggle.click(); await d.want("按按鈕", { open: true, options: ALL, focus: true }); await toggle.click(); await d.want("再按一次", { open: false }); await toggle.click();
      if (!(await page.getByRole("option", { name: /Tokyo.*12 人/ }).count())) throw new Error("清單裡看不到補充說明（detailOf），例如 Tokyo 是 12 人");
      await page.getByRole("option", { name: "Seoul" }).click(); await d.want("點 Seoul", { text: "Seoul", open: false, focus: true, log: ["seoul"] });
      await toggle.click(); await page.locator("h1").click(); await d.want("點標題", { open: false, text: "Seoul", log: ["seoul"] });
    });
    await test("受控：外面不收就顯示原本的，外面改了就跟著改", "controlled", async (d) => {
      await d.focus(); await d.keys("ArrowDown", "ArrowDown", "Enter"); await d.want("選了外面不收的 Tokyo", { text: "Taipei", log: ["tokyo"] });
      await page.locator("#to-seoul").click(); await d.want("外面改成 Seoul", { text: "Seoul" }); await page.locator("#to-none").click(); await d.want("外面清掉", { text: "", log: ["tokyo"] });
    });
    await test("清單開著時資料變了：仍停在同一間，不見了就不停在任何一項", "live", async (d) => {
      const change = (...ids: string[]) => page.evaluate((x) => { dispatchEvent(new CustomEvent("rooms", { detail: x })); }, ids);
      await d.focus(); await d.keys("ArrowDown", "ArrowDown"); await d.want("停在 Tokyo", { at: "Tokyo" });
      await change("osaka", "taipei", "tokyo", "seoul"); await d.want("最前面多了一間", { at: "Tokyo", options: ["Osaka", ...ALL] });
      await change("taipei", "seoul"); await d.want("Tokyo 被移除", { at: null, options: ["Taipei", "Seoul"] }); await d.keys("Enter"); await d.still("再按 Enter", { log: [] });
    });
    await test("同一頁兩個選單，互不干擾", "two", async (d) => {
      await d.focus(); await d.keys("ArrowDown", "ArrowDown"); await d.want("第二個停在 Tokyo", { at: "Tokyo" });
      const same = await page.evaluate(() => { const all = [...document.querySelectorAll("[id]")].map((e) => e.id); return all.filter((x, i) => all.indexOf(x) !== i); });
      if (same.length) throw new Error(`id 重複：${same[0]}`);
      await d.keys("Enter"); await d.want("第二個選 Tokyo", { text: "Tokyo" }); d.label = "會議室"; await d.want("第一個", { text: "" });
    }, "備用會議室");
    await test("60 間：停著的那項看得到，按一次方向鍵只動到幾個屬性", "many", async (d) => {
      await d.focus(); await d.keys("ArrowDown"); await d.want("打開", { at: "Room 01" });
      const n = await page.evaluate(async () => {
        const list = document.querySelector('[role="listbox"]')!, input = document.querySelector('[role="combobox"]')!; let count = 0; // 上一行已確認清單開著
        const watch = new MutationObserver((r) => { count += r.length; }); watch.observe(document.body, { subtree: true, childList: true, attributes: true, characterData: true });
        (globalThis as { __stop?: () => number }).__stop = () => { watch.disconnect(); return count; };
        return list.contains(input) ? -1 : 0;
      });
      if (n) throw new Error("輸入框不該放在清單裡");
      await d.keys("ArrowDown"); await d.want("按一次 ↓", { at: "Room 02" }); await pause(30);
      const touched = await page.evaluate(() => (globalThis as { __stop?: () => number }).__stop!());
      if (touched === 0) throw new Error("一處都沒動到，量測無效"); if (touched > 12) throw new Error(`按一次 ↓ 動到 DOM ${touched} 處`);
      for (let i = 0; i < 28; i++) await d.keys("ArrowDown"); await d.want("再按 28 次 ↓", { at: "Room 30" });
      const hidden = await page.evaluate(() => { const l = document.querySelector('[role="listbox"]')!.getBoundingClientRect(), o = document.querySelector('[role="option"][aria-selected="true"]')!.getBoundingClientRect(); return o.top < Math.max(l.top, 0) - 1 || o.bottom > Math.min(l.bottom, innerHeight) + 1; });
      if (hidden) throw new Error("停在 Room 30，但它捲在看不到的地方");
    });
    await test("換成英文：沒有殘留的中文，單複數由外面決定", "en", async (d) => {
      await d.focus(); await d.type("o"); await d.want("打 o", { status: "2 rooms", options: ["Tokyo", "Seoul"] }); await d.type("k"); await d.want("打 ok", { status: "1 room" });
      const left = await page.evaluate(() => [...document.querySelectorAll(".picker, .picker *")].flatMap((e) => [...[...e.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent ?? ""), ...["aria-label", "title", "placeholder", "aria-description", "aria-roledescription"].map((a) => e.getAttribute(a) ?? "")]).find((t) => /\p{Script=Han}/u.test(t)));
      if (left) throw new Error(`還有中文：「${left}」`);
    }, "Room");
    await test("axe-core：收起、展開、沒有結果，三種狀態都沒有違規", "form", async (d) => {
      await page.evaluate(AXE);
      const scan = async (when: string) => {
        const r = await page.evaluate(async () => { const x = await (globalThis as unknown as { axe: { run: (o: object) => Promise<{ violations: { id: string }[]; passes: unknown[] }> } }).axe.run({ runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] }); return { bad: x.violations.map((v) => v.id), ran: x.passes.length }; }); // 剛剛才注入
        if (!r.ran) throw new Error("axe 一條規則都沒有跑到"); if (r.bad.length) throw new Error(`${when}：${r.bad.join("、")}`);
      };
      await d.want("收起", { open: false }); await scan("收起"); await d.focus(); await d.keys("ArrowDown"); await d.want("展開", { open: true }); await scan("展開"); await d.type("zzz"); await d.want("沒有結果", { open: false }); await scan("沒有結果");
    });
    out.push({ name: "全程：屬性和畫面一致，aria-activedescendant 沒有指到不存在的東西", ok: looks > 0 && broken.size === 0, detail: looks ? ([...broken][0] ?? "") : "一次都沒有看到選單" });
    out.push({ name: "主控台沒有錯誤或 React 警告", ok: errors.size === 0, detail: [...errors][0] ?? "" });
  } finally { await context.close(); await server.close(); built.cleanup(); }
  return out;
}

if (import.meta.main) {
  const file = pickerFile(process.argv[2]), show = (items: Item[]) => { for (const i of items) check(i.name, i.ok, i.ok ? "" : i.detail); };
  console.log("型別"); show(checkTypes(file));
  console.log("行為"); show(await withBrowser((b) => checkPicker(file, b)));
  finish();
}
