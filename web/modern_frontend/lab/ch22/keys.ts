// 排程格的鍵盤行為：Tab 停幾次、只用鍵盤訂一間、焦點在別人的更新之後還在不在。
import { buildApp, type Built } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage, type Stage } from "../tools/stage.ts";
import type {} from "../app/src/probe.ts"; // __probe 的型別
import { BEFORE, BUTTONS, GRID } from "./versions.ts";

type Page = Stage["page"];
const here = (page: Page) => page.evaluate(() => {
  const el = document.activeElement as HTMLElement;
  return el === document.body ? "<body>" : (el.getAttribute("aria-label") ?? `#${el.id || el.textContent}`);
});
const press = async (page: Page, ...keys: string[]) => { for (const k of keys) await page.keyboard.press(k); };
/** 從搜尋框後面開始按 Tab，數焦點在板子裡停了幾次。 */
async function stops(page: Page): Promise<number> {
  await page.locator(".block").first().waitFor();
  await page.locator("#report").focus();
  for (let n = 0; n < 200; n++) {
    await page.keyboard.press("Tab");
    if (!(await page.evaluate(() => document.activeElement?.closest("#board")))) return n;
  }
  throw new Error("按了 200 次還沒走出板子");
}
const seen: Record<string, string> = {}, tabs: number[] = [];
const before = await buildApp({ overlays: BEFORE }), buttons = await buildApp({ overlays: BUTTONS }), grid = await buildApp({ overlays: GRID });
const at = (built: Built, fn: (s: Stage) => Promise<void>, server = {}) => stage({ built, init: "globalThis.__probe = {}", server }, fn);
try {
  console.log("-- 按 Tab 穿過板子要停幾次（3 間會議室）");
  for (const [name, built] of [["可以點的 div", before], ["每格一個 button", buttons], ["grid", grid]] as const) await at(built, async ({ page }) => {
    tabs.push(await stops(page));
    console.log(`${name}：${tabs.at(-1)} 次`);
  });

  console.log("-- 只用鍵盤訂一間 Seoul 16:00");
  await at(grid, async ({ page, server }) => {
    await page.locator(".block").first().waitFor();
    let keys = 0;
    const go = async (...k: string[]) => { keys += k.length; await press(page, ...k); };
    const log: string[] = [];
    while (!(await page.evaluate(() => document.activeElement?.closest("#board")))) await go("Tab");
    log.push(await here(page));
    await go("ArrowDown", "ArrowDown"); log.push(await here(page));
    await go(...Array<string>(16).fill("ArrowRight")); log.push(await here(page));
    await go("Enter");
    console.log(`  格子：${log.join(" → ")}\n  選取：aria-selected=${await page.evaluate(() => document.activeElement?.getAttribute("aria-selected"))}，朗讀「${await page.locator("#picked").innerText()}」`);
    await go("Tab"); log.push(await here(page));
    await go("Tab"); log.push(await here(page));
    await page.keyboard.type("面談");
    await go("Enter");
    await page.locator("#message", { hasText: "訂好了" }).waitFor();
    seen.booked = `${await page.locator("#message").innerText()}`;
    console.log(`  表單：${log.slice(-2).join(" → ")}\n  結果：${seen.booked}（按鍵 ${keys} 次，不含打字；POST ${server.calls.filter((c) => c.method === "POST").map((c) => c.status).join("、")}）`);
  });

  console.log("-- 上下移動穿過比較寬的預約");
  await at(grid, async ({ page }) => {
    await page.locator('[data-room="taipei"] [data-start="15:30"]').focus();
    const path = [await here(page)];
    for (const k of ["ArrowDown", "ArrowDown", "ArrowUp", "ArrowUp"]) { await press(page, k); path.push(await here(page)); }
    seen.path = path.join(" → ");
    console.log(`  ${seen.path}`);
  });

  console.log("-- 焦點停在 Seoul 16:00，這時志明訂走 15:30 到 17:00");
  await at(grid, async ({ page, server }) => {
    await page.locator('[data-room="seoul"] [data-start="16:00"]').focus();
    await page.request.post(`${server.url}/api/bookings`, { headers: { "x-user": "zhiming" }, data: { room: "seoul", title: "面試", date: "2026-12-02", start: "15:30", end: "17:00" } });
    await page.locator('[data-room="seoul"] .block').waitFor();
    seen.kept = await here(page);
    await press(page, "ArrowRight");
    console.log(`  焦點在「${seen.kept}」，再按右：「${await here(page)}」`);
  });

  console.log("-- 在預約上按 Enter");
  await at(grid, async ({ page, server }) => {
    await page.locator('.block[data-id="5"]').focus();
    await press(page, "Enter");
    console.log(`  對話框：${(await page.getByRole("dialog").innerText()).split("\n").filter(Boolean).join("／")}；焦點在「${await here(page)}」`);
    await press(page, "Escape");
    await page.locator("dialog").waitFor({ state: "detached" });
    seen.back = await here(page);
    console.log(`  按 Esc：焦點回到「${seen.back}」`);
    await press(page, "Enter");
    await page.request.delete(`${server.url}/api/bookings/5`, { headers: { "x-user": "zhiming" } });
    await page.getByRole("dialog").getByText("取消了").waitFor();
    await press(page, "Escape");
    await page.locator("dialog").waitFor({ state: "detached" });
    seen.gone = await here(page);
    console.log(`  看的時候被取消，再按 Esc：焦點在「${seen.gone}」`);
  });

  console.log("-- 60 間，按一次方向鍵");
  await at(grid, async ({ page }) => {
    await page.locator(".block").first().waitFor();
    const free = await page.evaluate(() => { // 挑一個上下兩間都空著的時間，才量得到兩格
      const starts = (room: string) => [...document.querySelectorAll<HTMLElement>(`[data-room="${room}"] .slot`)].map((c) => c.dataset.start);
      return starts("r1").find((t) => starts("r2").includes(t));
    });
    if (!free) throw new Error("找不到兩間都空著的時間");
    await page.locator(`[data-room="r1"] [data-start="${free}"]`).focus();
    await page.evaluate(() => { globalThis.__probe = {}; });
    await press(page, "ArrowDown");
    await page.waitForTimeout(100);
    seen.runs = await page.evaluate(() => `Board ${globalThis.__probe!.Board ?? 0} 次、Slot ${globalThis.__probe!.Slot ?? 0} 次`);
    const zero = await page.locator('#board [role="gridcell"][tabindex="0"]').count(), all = await page.locator('#board [role="gridcell"]').count();
    console.log(`  ${seen.runs}；${all} 格裡有 ${zero} 格是 Tab 停留點`);
    await page.locator("#query").pressSequentially("9");
    seen.found = await page.locator("#found").innerText();
    await page.locator("#report").focus();
    await press(page, "Tab");
    console.log(`  搜尋「9」：朗讀「${seen.found}」，停留點改到「${await here(page)}」`);
  }, { seed: "large" });
} finally { before.cleanup(); buttons.cleanup(); grid.cleanup(); }
check("Tab 停留點 0 → 72 → 1", tabs.join() === "0,72,1", tabs.join());
check("只用鍵盤訂得到", seen.booked!.includes("16:00–17:00，Seoul"));
check("穿過寬的預約，回到原本的時間", seen.path!.split(" → ")[2]!.startsWith("Seoul 15:30") && seen.path!.split(" → ")[4]!.startsWith("Taipei 15:30"));
check("格子被別人訂走，焦點落在取代它的那一格", seen.kept!.startsWith("Seoul 15:30 到 17:00"));
check("關閉對話框，焦點回到原本的時段", seen.back!.startsWith("Tokyo 15:00 到") && seen.gone! === "Tokyo 15:00，空著");
finish();
