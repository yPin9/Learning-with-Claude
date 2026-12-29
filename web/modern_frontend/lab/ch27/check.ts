// 四種路由跑同一套檢查。用真的瀏覽器操作，只看使用者看得到的結果。
import type { Page } from "@playwright/test";
import { kb } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage, type Stage } from "../tools/stage.ts";
import { VERSIONS } from "./versions.ts";

const link = (p: Page, name: string) => p.getByRole("link", { name, exact: true });
const h1 = (p: Page, text: string) => p.locator("h1", { hasText: text }).waitFor({ timeout: 1000 }).then(() => true, () => false);
const y = (p: Page) => p.evaluate(() => scrollY);
const DAY3 = "12月3日", TOKYO = "/rooms/r5?date=2026-12-03";

const TESTS: [string, (s: Stage) => Promise<boolean>][] = [
  ["直接打開內頁", async ({ page, url }) => { await page.goto(url + TOKYO); return h1(page, "Room 05"); }],
  ["重新整理還在同一頁", async ({ page }) => { await link(page, "後一天").click(); await h1(page, DAY3); await page.reload(); return h1(page, DAY3); }],
  ["按連結不重新載入整頁", async ({ page }) => {
    await page.evaluate(() => { document.body.dataset.mark = "1"; });
    await link(page, "Room 05").click();
    return (await h1(page, "Room 05")) && (await page.locator("body").getAttribute("data-mark")) === "1";
  }],
  ["上一頁、下一頁，畫面跟著網址", async ({ page }) => {
    await link(page, "後一天").click(); await h1(page, DAY3);
    await page.goBack(); const back = await h1(page, "12月2日");
    await page.goForward(); return back && (await h1(page, DAY3));
  }],
  ["按住 Ctrl 或 ⌘ 點連結，開新分頁", async ({ page, browser }) => {
    const opened = page.context().waitForEvent("page", { timeout: 1000 }).then(() => true, () => false);
    await link(page, "Room 05").click({ modifiers: ["ControlOrMeta"] });
    return (await opened) && (await h1(page, "12月2日")) && browser.isConnected();
  }],
  ["網址亂寫有交代", async ({ page, url }) => {
    await page.goto(`${url}/?date=2027-02-30`); const day = await h1(page, "12月2日");
    await page.goto(`${url}/rooms/mars`); const room = await h1(page, "找不到這一頁");
    await page.goto(`${url}/no/such/page`); return day && room && (await h1(page, "找不到這一頁"));
  }],
  ["分頁標題跟著換", async ({ page }) => { await link(page, "Room 05").click(); await h1(page, "Room 05"); return (await page.title()).startsWith("Room 05"); }],
  ["換頁後焦點到標題，只換日期就留在原地", async ({ page }) => {
    const focus = () => page.evaluate(() => document.activeElement?.textContent ?? "");
    await link(page, "後一天").focus(); await page.keyboard.press("Enter"); await h1(page, DAY3); await page.waitForTimeout(100);
    const stay = await focus();
    await link(page, "Room 05").focus(); await page.keyboard.press("Enter"); await h1(page, "Room 05"); await page.waitForTimeout(100);
    return stay === "後一天" && (await focus()) === "Room 05";
  }],
  ["前進到頂端，上一頁回到原來的位置", async ({ page }) => {
    await page.evaluate(() => scrollTo(0, 900)); await page.waitForTimeout(150);
    await link(page, "Room 30").click(); await h1(page, "Room 30"); await page.waitForTimeout(150);
    const top = await y(page);
    await page.goBack(); await h1(page, "12月2日"); await page.waitForTimeout(300);
    const back = await y(page);
    return top === 0 && Math.abs(back - 900) < 5;
  }],
  ["有沒送出的內容，按連結和上一頁都先問", async ({ page }) => {
    const asked: string[] = [];
    page.on("dialog", (d) => { asked.push(d.type()); void d.dismiss(); });
    await link(page, "Room 05").click(); await h1(page, "Room 05");
    await page.locator("#title").pressSequentially("面談");
    await link(page, "回到這一天").click(); await page.waitForTimeout(200);
    const one = await h1(page, "Room 05");
    await page.goBack().catch(() => null); await page.waitForTimeout(300);
    return one && asked.length === 2 && (await h1(page, "Room 05")) && (await page.locator("#title").inputValue()) === "面談";
  }],
  ["連按兩個連結，慢的不會蓋掉後按的", async ({ page }) => {
    await link(page, "後一天").click(); // 12/3 要等 500 毫秒
    await link(page, "Room 07").click(); await h1(page, "Room 07"); await page.waitForTimeout(700);
    return (await page.locator("h1").innerText()) === "Room 07";
  }],
  ["讀取失敗有交代", async ({ page, url }) => { await page.goto(`${url}/?date=2026-12-05`); return h1(page, "讀取失敗"); }],
];

const score: Record<string, string[]> = {}, middle: Record<string, string> = {};
let after: string[] = [];
for (const [name, overlays] of VERSIONS) {
  const fails: string[] = [];
  let slow = false; // 只有「連按」那一項讓 12/3 變慢
  await stage({
    root: "ch27/mini", overlays: [...overlays], open: null,
    server: {
      seed: "large", latency: (_, p) => (slow && p.includes("12-03") ? 500 : 5),
      handler: (req, res) => { // 12/5 的資料永遠讀不到
        if (!req.url?.startsWith("/api/") || !req.url.includes("date=2026-12-05")) return false;
        res.writeHead(500).end("{}");
        return true;
      },
    },
  }, async (s) => {
    for (const [title, run] of TESTS) {
      slow = title.startsWith("連按");
      const context = await s.browser.newContext({ locale: "zh-TW", timezoneId: "Asia/Taipei", viewport: { width: 1280, height: 800 } });
      context.setDefaultTimeout(4000);
      const page = await context.newPage();
      await page.goto(s.url);
      if (!(await h1(page, "12月2日"))) throw new Error(`${name} 首頁沒有出現，量測無效`);
      if (!(await run({ ...s, page }))) fails.push(title);
      await context.close();
    }
    const js = s.built.assets.filter((a) => a.name.endsWith(".js")).reduce((n, a) => n + a.gzip, 0);
    console.log(`${name}：${TESTS.length - fails.length}/${TESTS.length}，JavaScript ${kb(js)}（gzip）`);
    for (const f of fails) console.log(`  沒過：${f}`);

    slow = true; // 資料要 500 毫秒，在 200 毫秒時看一眼
    const page = await s.browser.newPage();
    await page.goto(s.url); await h1(page, "12月2日");
    await link(page, "後一天").click(); await page.waitForTimeout(200);
    const pending = page.locator("#pending"), says = (await pending.count()) ? await pending.innerText() : "";
    middle[name] = `${new URL(page.url()).search || "沒變"}，畫面 ${await page.locator("h1").innerText()}${says && `，提示「${says}」`}`;
    slow = false;
    if (name !== "React Router") return;
    await page.goto(s.url + TOKYO); await h1(page, "Room 05");
    const from = s.server.calls.length;
    await page.locator("#title").fill("面談"); await page.getByRole("button", { name: "送出" }).click();
    await page.locator("#bookings li", { hasText: "面談" }).waitFor();
    after = s.server.calls.slice(from).map((c) => `${c.method} ${c.path}`);
  });
  score[name] = fails;
}
console.log("-- 按下「後一天」，資料還沒回來時");
for (const [name, text] of Object.entries(middle)) console.log(`${name}：網址 ${text}`);
console.log(`-- React Router 送出一次表單的請求\n${after.join("、")}`);
check("最先想到的寫法被抓到，這套檢查有牙齒", (score["最先想到的"]?.length ?? 0) >= 5);
check("History API 版只差捲動位置和攔上一頁", score["History API"]?.length === 2);
check("Navigation API 版與 React Router 全部通過", !score["Navigation API"]?.length && !score["React Router"]?.length);
finish();
