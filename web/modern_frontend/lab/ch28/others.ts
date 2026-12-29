// 兩件小事：Transition 會不會互相等；藏起來的畫面還剩下什麼。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

const built = await buildApp({ root: "ch28" });
try {
  console.log("-- 慢的要 0.8 秒，快的要 0.1 秒，先按慢的");
  const fastAt: Record<string, number> = {};
  for (const [gap, name] of [[50, "隔 0.05 秒再按快的"], [0, "同一段程式裡一起觸發"]] as const) await stage({ built, open: "/two" }, async ({ page }) => {
    const t = await page.evaluate((ms) => { const [slow, fast] = document.querySelectorAll("button"), at = performance.now(); slow!.click(); if (ms) setTimeout(() => fast!.click(), ms); else fast!.click(); return at; }, gap); // 頁面固定兩個按鈕
    await page.waitForTimeout(1300);
    const log = (await page.evaluate(() => globalThis.__log)).map((x) => x.split("｜")).map(([who, at]) => ({ who, after: Number(at) - t }));
    if (log.length !== 2) throw new Error("兩邊沒有都出現，實驗無效");
    fastAt[name] = log.find((x) => x.who === "快")!.after; // 上一行確認過兩邊都在
    console.log(`${name}：${log.map((x) => `${x.who}的約 ${(x.after / 1000).toFixed(1)} 秒出現`).join("，")}`);
  });
  check("分開觸發的 Transition 不互相等", fastAt["隔 0.05 秒再按快的"]! < 500);
  check("同一段程式觸發的會一起等", fastAt["同一段程式裡一起觸發"]! > 700);
  console.log("-- 打字、加一，切走再切回來");
  const left: Record<string, string> = {};
  for (const [how, name] of [["if", "條件渲染"], ["activity", "<Activity>"]] as const) await stage({ built, open: `/views?how=${how}` }, async ({ page }) => {
    const toggle = page.getByRole("button", { name: "切換" });
    await page.locator("input").fill("帶投影片"); await page.getByRole("button", { name: "加一" }).click();
    await toggle.click(); await page.waitForTimeout(100);
    const hidden = await page.locator("#filters").count();
    await toggle.click();
    left[name] = `備註「${await page.locator("input").inputValue()}」、數字 ${await page.locator("output").innerText()}`;
    await page.waitForTimeout(100);
    console.log(`${name}：切走時 DOM ${hidden ? "還在" : "不見了"}；回來後${left[name]}；effect ${(await page.evaluate(() => globalThis.__log)).join(" → ")}`);
  });
  check("Activity 留住備註與 state，條件渲染不會", left["<Activity>"]!.includes("帶投影片") && left["條件渲染"]!.includes("「」"));
} finally { built.cleanup(); }
finish();
