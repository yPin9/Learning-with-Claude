// 送出之後欄位剩下什麼。先填 Seoul、面談、打勾，送出，等動作結束，再讀 DOM。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

const built = await buildApp({ root: "ch21" });
const left: Record<string, string> = {};
const CASES = [
  ["ok", "非受控，成功"], ["error", "非受控，回傳錯誤"], ["throw", "非受控，丟出例外"], ["keep", "非受控，錯誤附上原值"], ["remount", "非受控，附上原值，下拉再加 key"],
  ["plain", "受控，action"], ["block", "受控，action＋擋下 reset"], ["submit", "受控，onSubmit＋startTransition"],
] as const;
try {
  for (const [how, label] of CASES) {
    await stage({ built, open: `/reset?how=${how}` }, async ({ page }) => {
      await page.locator("select").selectOption("seoul");
      await page.locator('[name="title"]').fill("面談");
      await page.locator('[name="video"]').check();
      await page.getByRole("button").click();
      await page.waitForTimeout(200);
      left[how] = await page.evaluate(() => {
        const room = document.querySelector("select"), title = document.querySelector<HTMLInputElement>('[name="title"]'), video = document.querySelector<HTMLInputElement>('[name="video"]');
        if (!room || !title || !video) return "整個表單不見了";
        return `${room.value || "請選擇"}、${title.value || "空白"}、${video.checked ? "有勾" : "沒勾"}`;
      });
      const state = await page.locator("output").getAttribute("data-state", { timeout: 500 }).catch(() => null);
      console.log(`${label}：畫面 ${left[how]}${state ? `；state ${state}` : ""}`);
    });
  }
} finally { built.cleanup(); }
const blank = "請選擇、空白、沒勾", full = "seoul、面談、有勾";
check("成功或回傳錯誤都會清空，丟例外則整個表單消失", left.ok === blank && left.error === blank && left.throw === "整個表單不見了");
check("附上原值救得回文字與勾選，下拉要加 key", left.keep === "請選擇、面談、有勾" && left.remount === full);
check("受控的下拉與勾選也會被重設，和 state 對不上", left.plain === "請選擇、面談、沒勾");
check("擋下 reset 或改用 onSubmit 就不會", left.block === full && left.submit === full);
finish();
