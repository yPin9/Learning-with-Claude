// 端對端的情境。SHOWN 是規格寫明的；HIDDEN 只在失敗時說使用者看到什麼，加 --reveal 才說做了什麼。
import { CASES } from "../tools/repro.ts";
import type { Evidence } from "./contract.ts";
import { D2, D3, D4, need, say, type Desk, type Setup } from "./desk.ts";

export type Scene = { name: string; how?: string; setup?: Setup; run: (d: Desk) => Promise<void> };
const patches = (d: Desk) => d.count("PATCH");
const focusName = (d: Desk) => d.page.evaluate(() => { const e = document.activeElement; return !e || e === document.body ? "" : `${e.tagName} ${e.id || (e as HTMLElement).dataset.id || ""}`; }); // 有焦點的一定是 HTMLElement
/** 使用者看得到、報讀軟體也會唸的地方，現在寫著什麼。 */
const spoken = (d: Desk) => d.page.evaluate(() => [...document.querySelectorAll('output, [role="status"], [role="alert"], [aria-live="polite"], [aria-live="assertive"]')].map((e) => e.textContent).join(" "));

export const SHOWN: Scene[] = [
  { name: "拖曳：換一間、換時間，一次就送對", async run(d) {
    await d.open("/", 6);
    await d.drag(6, "seoul", "17:00");
    const sent = await d.take("PATCH /api/bookings/6");
    need(sent.version === "1", `If-Match 應該是 1，送出的是 ${sent.version ?? "沒有帶"}`);
    await d.at("#6 出現在 Seoul 17:00–18:30", 6, "seoul", "17:00", "18:30");
    const b = await d.row(6);
    need(b?.room === "seoul" && b.start === "17:00" && b.end === "18:30" && b.version === 2 && b.title === "供應商來訪" && b.bookedFor === "淑芬", `後端存的是 ${b?.room} ${b?.start}–${b?.end}，版本 ${b?.version}`);
    need((await d.box("adjust").count()) === 0, "已經成功了，對話框卻還開著");
  } },
  { name: "拖到一半反悔：Escape、放在板子外面、放回原位，都不送出", async run(d) {
    await d.open("/", 6);
    await d.drag(6, "seoul", "17:00", false); await d.page.keyboard.press("Escape"); await d.page.mouse.up();
    await d.drag(6, "seoul", "17:00", false); await d.page.mouse.move(600, 5, { steps: 5 }); await d.page.mouse.up();
    await d.drag(6, "seoul", "17:00", false);
    const home = (await d.block(6).boundingBox())!; // 上一行剛拖過它
    await d.page.mouse.move(home.x + 8, home.y + 20, { steps: 8 }); await d.page.mouse.up();
    if (await d.box("adjust").count()) await d.page.keyboard.press("Escape"); // 放回原位後跳出對話框也可以
    await d.adjust(6); await d.set("tokyo", "17:00", "18:00"); await d.save(); // 用一次真的修改當記號：在它之前不該有別的
    await d.closed("改成功"); const n = patches(d);
    need(n === 1 && (await d.row(6))?.version === 2, `只改了一次，卻送出 ${n} 次 PATCH`);
  } },
  { name: "只用鍵盤：走得到、打得開、改得成，焦點沒有掉", async run(d) {
    await d.open("/", 6);
    const { keyboard } = d.page, here = () => d.page.evaluate(() => { const e = document.activeElement; return { hit: !!e?.matches('[data-adjust="6"]'), grid: !!e?.closest('[role="grid"]') }; });
    let found = false;
    for (let i = 0; i < 140 && !found; i++) {
      await keyboard.press("Tab");
      let at = await here();
      if (at.grid && !at.hit) for (let row = 0; row < 4 && !at.hit; row++) { // 格子裡用方向鍵走
        await keyboard.press("Home"); at = await here();
        for (let x = 0; x < 24 && !at.hit; x++) { await keyboard.press("ArrowRight"); at = await here(); }
        if (!at.hit) await keyboard.press("ArrowDown");
      }
      found = at.hit;
    }
    need(found, 'Tab 與方向鍵都走不到 [data-adjust="6"]');
    await keyboard.press("Enter"); await d.until("按 Enter 出現 #adjust", () => d.box("adjust").count());
    need(await d.page.evaluate(() => !!document.activeElement?.closest("#adjust")), `打開之後焦點不在對話框裡，在「${await focusName(d)}」`);
    await d.set("tokyo", "17:00", "18:00"); await d.box("adjust-end").press("Enter");
    await d.at("#6 出現在 Tokyo 17:00–18:00", 6, "tokyo", "17:00", "18:00"); await d.closed("改成功");
    await d.until("改完之後焦點要留在有意義的地方，不能掉到頁面最上面", () => focusName(d));
    await d.until("朗讀區域要說出新的時段 17:00", async () => (await spoken(d)).includes("17:00"));
  } },
  { name: "撞到別人的時段：說出哪一段，內容留著，改了就能過", async run(d) {
    await d.open("/", 5, 6);
    await d.adjust(6); await d.set("tokyo", "15:30", "17:00"); await d.save();
    await d.until("說出 15:00–16:00 已經有人", async () => /15:00.*16:00/.test(await d.message()), () => d.message());
    need((await d.box("adjust-start").inputValue()) === "15:30", "剛剛填的時間不見了");
    await d.at("沒改成，#6 要在原位", 6, "taipei", "16:30", "18:00");
    await d.set("tokyo", "16:00", "17:30"); await d.save(); await d.closed("換到空的時段"); await d.at("#6 出現在 Tokyo 16:00–17:30", 6, "tokyo", "16:00", "17:30");
  } },
  { name: "E-4120：別人先移走了，兩邊都給看，照選的做", async run(d) {
    await d.open("/", 6); await d.live();
    await d.adjust(6);
    await d.change(6, { room: "tokyo", start: "17:00", end: "18:30" }); // 對話框開著，後面的板子會更新
    await d.at("後面的板子跟著更新", 6, "tokyo", "17:00", "18:30");
    await d.set("seoul", "16:00", "17:00"); await d.save();
    const first = await d.take("PATCH"); need(first.version === "1", `怡君是看著版本 1 改的，If-Match 送出 ${first.version ?? "空的"}`);
    const panel = await d.until("#clash 出現", async () => (await d.box("clash").allInnerTexts())[0], () => d.message());
    need(panel.includes("17:00–18:30") && panel.includes("16:00–17:00"), `要同時看得到 17:00–18:30 和 16:00–17:00，現在寫「${panel.replaceAll("\n", " ")}」`);
    await d.box("clash-mine").click(); await d.closed("選了照我的改");
    await d.at("照我的", 6, "seoul", "16:00", "17:00");
    await d.adjust(6); await d.change(6, { start: "18:00", end: "19:00" }); await d.set("seoul", "17:00", "17:30"); await d.save();
    await d.until("#clash 再出現", () => d.box("clash").count()); const n = patches(d);
    await d.box("clash-theirs").click(); await d.closed("選了留下現在的"); await d.at("留下對方的", 6, "seoul", "18:00", "19:00");
    need(patches(d) === n, "選了留下現在的，卻又送出修改");
  } },
  { name: "別人的預約：看得到，拖不動，也沒有調整的入口", async run(d) {
    await d.open("/", 5, 6);
    need((await d.page.locator('[data-adjust="5"]').count()) === 0, "#5 是志明訂的，不該有 data-adjust");
    await d.drag(5, "seoul", "17:00"); await d.page.keyboard.press("Escape");
    await d.adjust(6); await d.set("tokyo", "17:00", "18:00"); await d.save(); await d.closed("改自己的");
    need(d.count("PATCH /api/bookings/5") === 0, "送出了對別人預約的修改");
  } },
];

export const HIDDEN: Scene[] = [
  { name: "不確定的時候，不能說成功，也不能說失敗", how: "後端改好了，回應在路上弄丟。再按一次儲存會得到 412，但那是自己剛改的", async run(d) {
    await d.open("/", 6); await d.adjust(6); await d.set("seoul", "17:00", "18:00");
    d.hold("PATCH", "lost"); await d.save();
    await d.until("儲存之後沒有收到回應，要說「不確定」", async () => (await d.message()).includes("不確定") || !(await d.box("adjust").count()), () => d.message());
    d.free();
    if (await d.box("adjust").count()) { need((await d.box("adjust-start").inputValue()) === "17:00", "填好的內容不見了"); await d.save(); }
    await d.until("再按一次之後，要知道其實已經改好了", async () => { need(!(await d.box("clash").count()), "沒有別人改過，卻拿自己剛改的內容來問要用哪一個"); return !(await d.box("adjust").count()); }, () => d.message());
    const b = await d.row(6); need(b?.version === 2 && b.start === "17:00", `應該只改了一次，後端的版本是 ${b?.version}`);
    await d.at("畫面也要是新的", 6, "seoul", "17:00", "18:00");
  } },
  { name: "拖曳沒有成功，要說出來，不能悄悄彈回去", how: "拖曳放開後，閘道回 502 和一頁 HTML；後端其實沒有動", async run(d) {
    await d.open("/", 6); d.hold("PATCH", "refuse");
    await d.drag(6, "seoul", "17:00");
    await d.until("拖曳失敗，要有「不確定」的說明", async () => (await spoken(d)).includes("不確定"), () => spoken(d));
    d.free(); await d.until("沒改到就要在原位", async () => (await d.row(6))?.room === "taipei");
  } },
  { name: "訂房時沒有明確的答覆，不能說沒訂到", how: "POST 做完了，閘道回 503；再按一次送出", async run(d) {
    await d.open("/", 6);
    await d.page.locator('[data-room="seoul"] [data-start="16:00"]').click(); await d.box("title").fill("面談");
    d.hold("POST", 503); await d.box("submit").click();
    const text = () => d.page.locator("#message, form .error").allInnerTexts().then((t) => t.join("").trim());
    await d.until("訂房沒有收到明確的答覆，要說「不確定」", async () => (await text()).includes("不確定"), text);
    d.free(); await d.box("submit").click();
    await d.until("再送一次，要說訂好了", async () => (await text()).includes("訂好了"), text);
    need((await d.rows()).filter((b) => b.title === "面談").length === 1, "同一筆訂了兩次");
  } },
  { name: "改好的時段，不能又跳回舊的位置", how: "改之前送出的清單，改完之後才到", async run(d) {
    await d.open("/", 6); await d.live();
    d.hold(`GET /api/bookings?date=${D2}`, undefined, true); // 內容先定案，扣在路上
    await d.book(D2, "seoul", "19:00", "19:30"); // 有變動，畫面會重抓
    const old = await d.take(`GET /api/bookings?date=${D2}`); // 這份清單裡的 #6 還在 Taipei
    d.free();
    await d.adjust(6); await d.set("tokyo", "17:00", "18:30"); await d.save(); await d.closed("改成功");
    await d.at("新的位置", 6, "tokyo", "17:00", "18:30");
    old.release(); await d.until("舊的清單送達", () => old.done);
    await d.book(D2, "tokyo", "19:00", "19:30"); await d.until("之後的變動也看得到", async () => (await d.page.locator('[data-room="tokyo"] .block').filter({ visible: true }).count()) === 3);
    const trail = (await d.trail()).map((s) => JSON.parse(s) as Awaited<ReturnType<Desk["spot"]>>), first = trail.findIndex((s) => s?.room === "tokyo"); // 自己寫進去的
    const back = trail.slice(first).find((s) => s && s.room !== "tokyo");
    need(first >= 0 && !back, `到了新位置之後，又出現在 ${say(back ?? null)}`);
  } },
  { name: "正在改的那筆被取消了，要說出來", how: "對話框開著，另一台電腦取消了同一筆", async run(d) {
    await d.open("/", 6); await d.adjust(6); await d.set("seoul", "17:00", "18:00");
    await d.cancel(6);
    if (await d.box("adjust-save").count()) await d.save().catch(() => {}); // 對話框也可能自己先換成說明
    await d.until("說出這筆已經取消", async () => /取消|不在|不存在/.test((await d.text("adjust")) + (await spoken(d))));
    await d.page.keyboard.press("Escape"); await d.until("畫面上拿掉這一筆", async () => !(await d.spot(6)));
    need((await d.page.locator("#date").count()) === 1, "整頁壞掉了");
  } },
  { name: "對方只改了主旨，我的時段要能存，主旨要留著", how: "版本變了，但時段沒有人動過", async run(d) {
    await d.open("/", 6); await d.adjust(6); await d.change(6, { title: "供應商簽約" });
    await d.set("seoul", "17:00", "18:00"); await d.save();
    await d.until("存進去，或問要用哪一個", async () => (await d.box("clash").count()) || !(await d.box("adjust").count()), () => d.message());
    if (await d.box("clash").count()) await d.box("clash-mine").click();
    await d.closed("選完之後"); const b = await d.row(6);
    need(b?.title === "供應商簽約" && b.start === "17:00" && b.room === "seoul", `後端存的是「${b?.title}」${b?.room} ${b?.start}`);
  } },
  { name: "斷線期間的變動，連回來要補上", how: "切斷即時通知，在重新連上之前讓別人訂一筆", async run(d) {
    await d.open("/", 6); await d.live();
    d.server.dropLive(); await d.until("連線斷掉", () => d.server.live() === 0);
    const b = await d.book(D2, "seoul", "19:00", "19:30");
    await d.until("斷線期間別人訂的那一筆出現", () => d.spot(b.id));
  } },
  { name: "看不懂的資料，要說少了幾筆", how: "12/3 有一筆 start 是 null", setup: { seed: "dirty" }, async run(d) {
    await d.open(`/?date=${D3}`);
    await d.until("畫出其餘的並說少了 1 筆，或整天說讀不到", async () => { const s = await spoken(d); return (await d.spot(1)) ? /1\s*筆/.test(s) : /讀不到|無法/.test(s); }, () => spoken(d));
  } },
  { name: "一開始就讀不到會議室，不能是一塊空白的板子", how: "/api/rooms 先回 503，之後恢復", async run(d) {
    d.hold("GET /api/rooms", "refuse"); await d.open("/");
    await d.until("說出讀不到", async () => /讀不到|沒有讀到|無法|失敗/.test(await spoken(d)), () => spoken(d)); d.free();
    const again = d.page.getByRole("button", { name: /再試|重試|重新/ }).filter({ visible: true }).first();
    if (await again.count()) await again.click().catch(() => {}); // 自己恢復也可以
    await d.until("恢復之後看得到三間會議室", async () => (await d.page.locator("[data-room]").count()) === 3);
  } },
  { name: "按下去選到的時間，要和看到的位置一致", how: "12/2 的 Taipei 有一筆 16:30–18:00。拿空的那一列當尺，比對其他列同一個時間的左右位置", async run(d) {
    await d.open("/", 5, 6);
    const off = await d.page.evaluate(() => {
      const shown = (sel: string) => [...document.querySelectorAll<HTMLElement>(sel)].filter((e) => e.checkVisibility()), left = (e: HTMLElement) => e.getBoundingClientRect().left;
      const ruler = new Map(shown('[data-room="seoul"] .slot').map((e) => [e.dataset.start, left(e)]));
      return shown('[data-room]:not([data-room="seoul"]) :is(.slot, .block)').filter((e) => Math.abs(left(e) - (ruler.get(e.dataset.start) ?? -99)) > 5).map((e) => `${e.closest<HTMLElement>("[data-room]")?.dataset.room} 的 ${e.dataset.start}`);
    });
    need(!off.length, `${off.length} 格的位置和時間對不上，第一個是 ${off[0]}`);
  } },
  { name: "網址寫不存在的日子，回到今天", how: "?date=2027-02-30", async run(d) {
    await d.open("/?date=2027-02-30", 6);
    const date = await d.page.locator("#date").getAttribute("data-date"); need(date === D2, `停在 ${date}`);
    await d.open(`/?date=${D4}`, 3);
  } },
];

/** 數渲染次數的兩條要先確認探針還在，否則「0 次」只是沒有量到。 */
const counted = (id: string, name: string): Evidence => ({ ...CASES[id]!, async run(s) {
  await s.page.locator(".block").first().waitFor();
  need(await s.page.evaluate((n) => (globalThis.__probe?.[n] ?? 0) > 0, name), `量不到：元件裡的 probe("${name}") 不見了`);
  return CASES[id]!.run(s);
} });
/** 13 個已知問題。FE-03 原本假設清單裡只有一顆按鈕，FE-13 原本靠 150 毫秒的時間差，這裡換成自己的寫法。 */
export const KNOWN: Record<string, Evidence> = {
  ...CASES, "FE-02": counted("FE-02", "Board"), "FE-04": counted("FE-04", "Slot"),
  "FE-03": { ...CASES["FE-03"]!, async run(s) {
    await s.page.getByRole("button", { name: "後一天" }).click();
    const items = s.page.locator("#mine li");
    await items.nth(1).waitFor();
    await items.nth(0).locator("input").fill("帶投影片");
    await items.nth(0).getByRole("button", { name: "取消" }).click();
    await s.page.waitForFunction(() => document.querySelectorAll("#mine li").length === 1);
    const note = await items.nth(0).locator("input").inputValue();
    return { bad: note !== "", detail: `剩下「${(await items.nth(0).innerText()).split("\n")[0]}」，備註「${note}」` };
  } },
  "FE-13": { title: CASES["FE-13"]!.title, async run(s) {
    await s.page.locator('[data-id="5"]').first().waitFor();
    let release = () => {};
    const gate = new Promise<void>((ok) => { release = ok; });
    await s.page.route(/bookings\?date=2026-12-03/, async (r) => { await gate; await r.continue().catch(() => {}); });
    await s.page.getByRole("button", { name: "後一天" }).click();
    await s.page.waitForFunction(() => document.querySelector("#date")?.getAttribute("data-date") === "2026-12-03" || document.querySelector('[aria-busy="true"]'));
    const date = await s.page.locator("#date").getAttribute("data-date"), rows = await s.page.locator(".block").allInnerTexts(), busy = await s.page.locator('[aria-busy="true"]').count();
    release();
    const mixed = date === D3 && rows.length > 0; // 標題還停在前一天、一起等，也算對，但要標示
    return { bad: mixed || !busy, detail: `標題 ${date}，格子「${rows.join("、") || "空的"}」，${busy ? "有" : "沒有"}標示讀取中` };
  } },
};
