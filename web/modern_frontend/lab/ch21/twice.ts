// 連按兩下送出幾次、焦點去了哪裡；回應在路上弄丟時，重送會怎樣。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

const built = await buildApp({ root: "ch21" });
const got: Record<string, string> = {}, again: string[] = [];
try {
  console.log("-- 後端要 300 毫秒，連按兩次");
  for (const [how, label] of [["none", "什麼都不擋"], ["disabled", "disabled"], ["aria", "aria-disabled＋擋下送出"]] as const) {
    for (const by of ["滑鼠", "Enter"] as const) await stage({ built, open: `/twice?how=${how}`, server: { latency: 300 } }, async ({ page, server }) => {
      const button = page.getByRole("button");
      if (by === "滑鼠") await button.dblclick();
      else { await button.focus(); await page.keyboard.press("Enter"); await page.keyboard.press("Enter"); }
      await page.waitForTimeout(100);
      const focus = await page.evaluate(() => (document.activeElement?.tagName === "BUTTON" ? "還在按鈕上" : `掉到 <${document.activeElement?.tagName.toLowerCase()}>`));
      await page.waitForTimeout(700);
      got[how + by] = `POST ${server.calls.length} 次（${server.calls.map((c) => c.status).join("、")}），畫面說「${await page.locator("output").innerText()}」，焦點${focus}`;
      console.log(`${label}，${by}：${got[how + by]}`);
    });
  }
} finally { built.cleanup(); }

console.log("-- 第一次送出：後端已經訂好，回應卻在路上弄丟；使用者再按一次");
for (const [name, overlays] of [["v1", []], ["ch21/app", ["ch21/app"]]] as const) {
  await stage({ overlays: [...overlays] }, async ({ page, server }) => {
    let lost = 0;
    await page.route("**/api/bookings", async (route) => {
      if (route.request().method() !== "POST" || lost++) return route.continue();
      await route.fetch(); // 後端收到、也處理了
      await route.abort(); // 瀏覽器只看到斷線
    });
    await page.locator('[data-room="seoul"] [data-start="16:00"]').click();
    await page.locator("#title").fill("面談");
    const say = async () => { await page.locator("#submit").click(); await page.waitForTimeout(200); return page.locator("#message").innerText(); };
    const first = await say(), second = await say();
    const rows = (await (await page.request.get(`${server.url}/api/bookings?date=2026-12-02&room=seoul`)).json()) as unknown[];
    again.push(second);
    console.log(`${name}\n  第一次：${first}\n  第二次：${second}\n  後端有 ${rows.length} 筆（回應 ${server.calls.filter((c) => c.method === "POST").map((c) => c.status).join("、")}）`);
  });
}
check("沒有擋就送兩次，兩種擋法都只送一次", ["滑鼠", "Enter"].every((b) => got[`none${b}`]!.includes("2 次") && got[`disabled${b}`]!.includes("1 次") && got[`aria${b}`]!.includes("1 次")));
check("disabled 會弄丟焦點，aria-disabled 不會", got.disabledEnter!.includes("掉到") && got.ariaEnter!.includes("還在"));
check("回應弄丟後重送：v1 說失敗，ch21 說訂好了", again[0]!.includes("失敗") && again[1]!.startsWith("訂好了"));
finish();
