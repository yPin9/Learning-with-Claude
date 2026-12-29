// 現行導覽與搜尋的三個實測：用詞、觸控上的懸停選單、搜尋框認得什麼。
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const srv = await start();
const browser = await chromium.launch();

const desk = await browser.newPage();
await desk.goto(srv.url + "/");
const words = await desk.locator("nav a, nav .menu").evaluateAll((e) => e.map((x) => x.firstChild.textContent));
const want = ["會議室", "預約", "取消", "訂"];
console.log(`[用詞] 導覽：${words.join("、")}`);
console.log(`  使用者會找的字 ${want.map((w) => `「${w}」${words.some((x) => x.includes(w)) ? "有" : "沒有"}`).join("、")}`);

const ctx = await browser.newContext({ viewport: { width: 390, height: 800 }, isMobile: true, hasTouch: true });
const phone = await ctx.newPage();
await phone.goto(srv.url + "/");
const menu = phone.locator("nav .menu", { hasText: "登記作業" }), sub = menu.locator(".sub");
const state = async () => ((await sub.isVisible()) ? "打開" : "關著");
console.log("[觸控] 390 px 寬的模擬手機");
console.log(`  載入後：子選單${await state()}，有沒有箭頭之類的提示：${/[▾▼⌄›]/.test(await menu.innerText()) ? "有" : "沒有"}`);
await phone.touchscreen.tap(...Object.values(await menu.evaluate((e) => { const r = e.getBoundingClientRect(); return { x: r.x + 20, y: r.y + r.height / 2 }; })));
await phone.waitForTimeout(200);
console.log(`  點一下「作業」：子選單${await state()}`);
await phone.touchscreen.tap(...Object.values(await menu.evaluate((e) => { const r = e.getBoundingClientRect(); return { x: r.x + 20, y: r.y + r.height / 2 }; })));
await phone.waitForTimeout(200);
console.log(`  再點一下想收起來：子選單${await state()}`);
const sem = await menu.evaluate((e) => ({ tag: e.tagName, role: e.getAttribute("role"), tabindex: e.getAttribute("tabindex"), exp: e.getAttribute("aria-expanded") }));
console.log(`  這個選單是 <${sem.tag.toLowerCase()}>，role=${sem.role}、tabindex=${sem.tabindex}、aria-expanded=${sem.exp}`);

console.log("[搜尋] 空間檢索的關鍵字框");
await desk.goto(srv.url + "/rooms.html");
await desk.waitForSelector(".card");
for (const q of ["tokyo", "會議室", "視訊", "12", "東京"]) {
  await desk.fill("#q", q);
  await desk.waitForTimeout(50);
  const n = await desk.locator(".card").count(), all = await desk.locator("#list").innerText();
  console.log(`  「${q}」→ ${n} 間${n ? "（" + all.trim().split("　")[0] + "）" : "，畫面空白"}`);
}
await browser.close();
await srv.close();
