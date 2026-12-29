// 排程板的日期進網址：重新整理、分享、上一頁、亂寫的網址。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

const BEFORE = ["ch15/app", "ch16/app", "ch17/app", "ch18/app", "ch21/app", "ch22/app"];
const built = await buildApp({ overlays: [...BEFORE, "ch27/app"] });
try {
  await stage({ built }, async ({ page, url, server, errors }) => {
    const date = (p = page) => p.locator("#date").getAttribute("data-date");
    const next = () => page.getByRole("button", { name: "後一天" }).click();
    await next(); await next();
    const here = page.url().slice(url.length);
    console.log(`按兩次後一天：網址 ${here}，標題「${await page.title()}」`);
    const other = await page.context().newPage();
    await other.goto(url + here);
    await other.locator('.block[data-id="3"]').waitFor();
    const shared = await date(other);
    await other.close();
    console.log(`把網址貼到另一個分頁：${shared}`);
    await page.goBack();
    const back = await date();
    await page.locator('.block[data-id="1"]').waitFor();
    console.log(`按上一頁：${back}，格子「${(await page.locator(".block").allInnerTexts()).join("、")}」，連線 ${server.live()} 條`);
    check("網址、分享、上一頁一致", here === "/?date=2026-12-04" && shared === "2026-12-04" && back === "2026-12-03");
    check("換日期沒有重開即時連線", server.calls.filter((c) => c.path === "/api/events").length === 2, "兩個分頁各一次");
    await page.goto(`${url}/?date=2026-12-03&from=mail#mine`);
    await next();
    check("換日期時保留其他參數", page.url().endsWith("/?date=2026-12-04&from=mail#mine"), page.url().slice(url.length));
    check("主控台沒有錯誤", errors.length === 0, errors.join());
  });
} finally { built.cleanup(); }

console.log("-- 亂寫的網址，畫面用哪一天");
const BAD = ["", "?date=", "?date=2027-02-30", "?date=2027-13-01", "?date=明天", "?date=2027-1-5", "?date=2026-12-03&date=2026-12-04", "?date=2026-12-03"];
const used: Record<string, string[]> = {};
for (const [name, overlay] of [["只檢查格式", "answers/fixed"], ["ch27/app", "ch27/app"]] as const) {
  await stage({ overlays: [overlay], open: null }, async ({ page, url }) => {
    used[name] = [];
    for (const q of BAD) {
      await page.goto(`${url}/${q}`);
      used[name].push((await page.locator("#date").getAttribute("data-date"))!); // v1 一定有這個屬性
    }
    if (name === "只檢查格式") {
      await page.goto(`${url}/?date=2027-02-30`);
      console.log(`${name}，2 月 30 日的標題是「${await page.locator("#date").innerText()}」`);
      await page.locator('[data-room="seoul"] [data-start="16:00"]').click();
      await page.locator("#title").fill("面談");
      await page.locator("#submit").click();
      await page.locator("#message", { hasText: "訂好了" }).waitFor();
      const rows = await (await page.request.get(`${url}/api/bookings?date=2027-02-30`)).json() as { date: string; title: string }[];
      console.log(`  還訂得到：後端存下 ${rows[0]?.date}「${rows[0]?.title}」`);
    }
  });
}
for (const [i, q] of BAD.entries()) console.log(`${q || "（沒有參數）"} → ${used["只檢查格式"]![i]}；${used["ch27/app"]![i]}`);
check("不存在的日期改用今天", used["ch27/app"]![2] === "2026-12-02" && used["只檢查格式"]![2] === "2027-02-30");
finish();
