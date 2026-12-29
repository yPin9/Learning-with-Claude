// 朗讀區域的文字什麼時候變、變成什麼。量的是 DOM，不是報讀軟體真的唸出來的聲音。
// 順便量兩件看得到的事：焦點外框何時出現；窄螢幕上焦點走到畫面外，會不會自己捲過去。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { GRID } from "./versions.ts";

const built = await buildApp({ overlays: GRID });
const said: Record<string, string[]> = {};
try {
  await stage({ built }, async ({ page }) => {
    await page.locator(".block").first().waitFor();
    await page.evaluate(() => {
      const live = 'output, [role="status"], [role="alert"], [aria-live]', log: string[] = [];
      Object.assign(globalThis, { log });
      new MutationObserver((records) => {
        const touched = new Set<Element>();
        for (const r of records) { const el = (r.target instanceof Element ? r.target : r.target.parentElement)?.closest(live); if (el) touched.add(el); }
        for (const el of touched) if (el.textContent) log.push(el.textContent);
      }).observe(document.body, { subtree: true, childList: true, characterData: true });
    });
    const step = async (name: string, act: () => Promise<unknown>) => {
      await act();
      await page.waitForTimeout(300);
      said[name] = await page.evaluate(() => (globalThis as unknown as { log: string[] }).log.splice(0)); // 上面剛放進去的
      console.log(`${name}：${said[name].map((t) => `「${t}」`).join("、") || "沒有"}`);
    };
    const press = async (key: string, times = 1) => { for (let i = 0; i < times; i++) await page.keyboard.press(key); };
    await page.locator('[data-room="tokyo"] [data-start="08:00"]').focus();
    await step("方向鍵走 12 格", () => press("ArrowRight", 12));
    await step("Enter 選取", () => press("Enter"));
    await step("換到後一天", () => page.getByRole("button", { name: "後一天" }).click());
    await step("搜尋打「ta」", () => page.locator("#query").pressSequentially("ta"));
  });
  let ring = "", view = "";
  await stage({ built, context: { viewport: { width: 375, height: 700 } } }, async ({ page }) => {
    const cell = page.locator('[data-room="taipei"] [data-start="08:30"]');
    await cell.click();
    const visible = () => page.evaluate(() => document.activeElement?.matches(":focus-visible"));
    ring = `滑鼠點選 ${await visible()}`;
    await page.keyboard.press("ArrowRight");
    ring += `，方向鍵 ${await visible()}`;
    await page.keyboard.press("End");
    view = await page.evaluate(() => {
      const c = document.activeElement!.getBoundingClientRect(), b = document.querySelector("#board")!.getBoundingClientRect(); // 剛按過 End
      return `${(document.activeElement as HTMLElement).dataset.start} 在可見範圍內 ${c.left >= b.left - 1 && c.right <= b.right + 1}，整頁寬 ${document.documentElement.scrollWidth}`;
    });
    console.log(`:focus-visible：${ring}\n375 px 寬，按 End：${view}`);
  });
  check("移動焦點時，朗讀區域不出聲", said["方向鍵走 12 格"]!.length === 0);
  check("選的時段在新的一天已經被訂走，會說", said["換到後一天"]!.some((t) => t.startsWith("Tokyo 14:00 這一天")));
  check("外框只在鍵盤操作時出現", ring === "滑鼠點選 false，方向鍵 true", ring);
  check("焦點走出畫面會跟著捲，整頁不變寬", view === "19:30 在可見範圍內 true，整頁寬 375", view);
} finally { built.cleanup(); }
finish();
