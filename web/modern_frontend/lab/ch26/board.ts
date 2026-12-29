// 快取版裝進排程板：取消失敗、回應弄丟、內容沒變的重抓、離線、讀不出來的預約，以及多了幾 kB。
import type { Booking } from "../shared/domain.ts";
import { buildApp, kb, type Built } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage, type Stage } from "../tools/stage.ts";

declare global {
  var __probe: Record<string, number> | undefined;
}
const BASE = ["ch15/app", "ch16/app", "ch17/app", "ch18/app", "ch21/app", "ch22/app", "ch25/app"];
const before = await buildApp({ overlays: BASE }), after = await buildApp({ overlays: [...BASE, "ch26/app"] });
const next = (s: Stage) => s.page.getByRole("button", { name: "後一天" }).click();
const look = async (s: Stage) => `格子「${(await s.page.locator(".block").allInnerTexts()).join("、") || "空的"}」，清單 ${await s.page.locator("#mine li").count()} 筆，訊息「${await s.page.locator("#mine-message").innerText()}」`;
const js = (b: Built) => b.assets.filter((a) => a.name.endsWith(".js")).reduce((n, a) => n + a.gzip, 0);
try {
  for (const [name, reaches] of [["後端回 500", false], ["後端取消了，回應弄丟", true]] as const) {
    await stage({ built: after, server: { latency: 100 } }, async (s) => {
      await next(s);
      await s.page.locator('[data-id="1"]').first().waitFor();
      await s.page.route("**/api/bookings/1", async (r) => {
        await new Promise((ok) => setTimeout(ok, 300));
        if (reaches) { await r.fetch(); await r.abort(); } else await r.fulfill({ status: 500, json: {} });
      });
      await s.page.locator('#mine li[data-id="1"]').getByRole("button").click();
      await s.page.waitForTimeout(80);
      console.log(`-- 取消「週會」，${name}\n剛按下：${await look(s)}`);
      await s.page.waitForTimeout(900);
      const end = await look(s);
      console.log(`之後：${end}`);
      check(name, reaches ? end.includes("清單 1 筆，訊息「」") : end.includes("清單 2 筆") && end.includes("沒有取消成功"));
    });
  }
  console.log("-- 寫了備註才取消，後端回 500");
  const notes: string[] = [];
  for (const [name, overlays] of [["ch26/app", [...BASE, "ch26/app"]], ["練習 2 的解法", [...BASE, "ch26/app", "ch26/keep"]]] as const) {
    await stage({ overlays: [...overlays] }, async (s) => {
      await next(s);
      await s.page.route("**/api/bookings/1", async (r) => { await new Promise((ok) => setTimeout(ok, 200)); await r.fulfill({ status: 500, json: {} }); });
      const li = s.page.locator('#mine li[data-id="1"]');
      await li.locator("input").fill("帶投影片");
      await li.getByRole("button").click();
      await s.page.locator("#mine-message", { hasText: "沒有取消成功" }).waitFor();
      notes.push(await li.locator("input").inputValue());
      console.log(`${name}：備註「${notes.at(-1)}」`);
    });
  }
  check("整列拿掉會弄丟備註，留著列就不會", notes[0] === "" && notes[1] === "帶投影片");
  console.log("-- 重抓一次，內容沒有變，各元件執行幾次");
  const runs: number[] = [];
  for (const [name, built] of [["ch25/app", before], ["ch26/app", after]] as const) {
    await stage({ built, init: "globalThis.__probe = {}" }, async (s) => {
      await s.page.locator(".block").first().waitFor();
      await s.page.waitForTimeout(200);
      await s.page.evaluate(() => { globalThis.__probe = {}; });
      const sent = s.server.calls.length;
      s.server.push({ type: "updated", booking: { id: 5 } as Booking }); // 畫面只當成「有變動」，不讀內容
      await s.page.waitForTimeout(300);
      if (s.server.calls.length !== sent + 1) throw new Error("沒有重抓，實驗無效");
      const n = await s.page.evaluate(() => globalThis.__probe?.Board ?? 0);
      runs.push(n);
      console.log(`${name}：Board ${n} 次`);
    });
  }
  check("內容沒變，結構共享讓畫面不必重跑", runs[0]! > 0 && runs[1] === 0);

  console.log("-- 離線時換到沒看過的一天，再回到看過的");
  await stage({ built: after }, async (s) => {
    await s.page.locator(".block").first().waitFor();
    await s.page.context().setOffline(true);
    await next(s);
    await s.page.waitForTimeout(4000);
    const unseen = await s.page.locator("#mine p").innerText();
    await s.page.getByRole("button", { name: "前一天" }).click();
    console.log(`12/3 等了 4 秒：清單「${unseen}」\n回到 12/2：${await look(s)}`);
    check("離線時一直是讀取中，不會變成失敗", unseen === "讀取中…");
    await next(s);
    await s.page.context().setOffline(false);
    await s.page.locator('[data-id="1"]').first().waitFor();
    console.log("恢復連線：12/3 自己補抓回來了");
  });
  console.log("-- 離線時按取消");
  await stage({ built: after }, async (s) => {
    await next(s);
    await s.page.locator('#mine li[data-id="1"]').waitFor();
    await s.page.context().setOffline(true);
    await s.page.locator('#mine li[data-id="1"]').getByRole("button").click();
    await s.page.locator("#mine-message", { hasText: "沒有取消成功" }).waitFor();
    const end = await look(s);
    console.log(end);
    check("離線取消要說沒成功，不能默默排隊", end.includes("清單 2 筆"));
  });
  console.log("-- 後端一直回 500，換到 12/3");
  await stage({ built: after }, async (s) => {
    await s.page.locator(".block").first().waitFor();
    await s.page.route("**/api/bookings?date=2026-12-03", (r) => r.fulfill({ status: 500, json: { code: "E-5000" } }));
    const t = performance.now();
    await next(s);
    await s.page.getByText("讀不到這一天的預約").waitFor();
    const took = Math.round((performance.now() - t) / 1000);
    console.log(`約 ${took} 秒後才說「讀不到」，中間重試了兩次`);
    check("失敗要說出來", took >= 2 && took <= 5);
  });

  console.log("-- 有一筆資料壞掉（疊上 ch10/app 與 ch26/unreadable）");
  await stage({ overlays: [...BASE, "ch10/app", "ch26/app", "ch26/unreadable"], server: { seed: "dirty" } }, async (s) => {
    await next(s);
    const p = s.page.locator("#unreadable");
    await p.waitFor();
    console.log(await p.innerText());
    check("畫面說出少了幾筆", (await p.innerText()).includes("1 筆"));
  });
  console.log(`-- 首頁 JavaScript（gzip）：${kb(js(before))} → ${kb(js(after))}`);
} finally { before.cleanup(); after.cleanup(); }
finish();
