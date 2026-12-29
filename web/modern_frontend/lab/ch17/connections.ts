// 排程板的即時連線：v1、只補清理、再把日期拿掉。數伺服器端的連線，以及一次變動引發幾個請求。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

const VERSIONS = [["v1", []], ["補上清理", ["ch17/cleanup"]], ["ch17/app", ["ch17/app"]]] as const;
const live: number[] = [], opened: number[] = [], refetch: number[] = [], stuck: number[] = [], tabs: string[] = [];
for (const [name, overlays] of VERSIONS) {
  const built = await buildApp({ overlays: [...overlays] });
  try {
    await stage({ built }, async ({ page, server, url }) => {
      const next = () => page.getByRole("button", { name: "後一天" }).click();
      const events = () => server.calls.filter((c) => c.path === "/api/events").length;
      await page.locator('.block[data-id="5"]').waitFor();
      for (let i = 0; i < 4; i++) { await next(); await page.waitForTimeout(100); }
      live.push(server.live()); opened.push(events());
      const from = server.calls.length;
      server.push({ type: "updated", booking: { id: 5, room: "tokyo", title: "專案週報", date: "2026-12-02", start: "15:00", end: "16:00", owner: "zhiming", bookedFor: null, version: 2 } });
      await page.waitForTimeout(200);
      const dates = server.calls.slice(from).filter((c) => c.method === "GET").map((c) => c.path.slice(-5)).sort();
      refetch.push(dates.length);
      console.log(`${name}：換 4 天後，連線 ${live.at(-1)} 條，總共開過 ${opened.at(-1)} 次；有人改一筆，重抓 ${dates.length} 次（${dates.join("、")}）`);
      for (let i = 0; i < 2; i++) { await next(); await page.waitForTimeout(100); }
      const before = server.calls.length;
      await page.waitForTimeout(1500); // 給卡住的請求足夠的時間
      const got = server.calls.filter((c) => c.path.endsWith("date=2026-12-08")).length;
      stuck.push(got);
      console.log(`  再換 2 天，停在「${await page.locator("#date").innerText()}」，1.5 秒後伺服器${got ? "收到了" : "沒有收到"}這一天的請求`);
      if (server.calls.length < before) throw new Error("紀錄變少了，量測無效");
      await page.locator('[data-room="seoul"] [data-start="16:00"]').click();
      await page.locator("#title").fill("面談");
      await page.locator("#submit").click();
      await page.waitForTimeout(500);
      const posts = server.calls.filter((c) => c.method === "POST").length;
      const second = await (await page.context().newPage()).goto(url, { timeout: 2000 }).then(() => "打得開", () => "2 秒內打不開");
      tabs.push(second);
      console.log(`  這時送出預約，伺服器收到 ${posts} 次；第二個分頁 ${second}`);
    });
  } finally { built.cleanup(); }
}
console.log("-- 怡君換到 12/3，12/2 的回應比較慢，這時有人改了預約");
const shown: string[] = [];
for (const [name, overlays] of [VERSIONS[0], VERSIONS[2]]) {
  await stage({ overlays: [...overlays], server: { latency: (_, p) => (p.includes("date=2026-12-02") ? 150 : 0) } }, async ({ page, server }) => {
    await page.locator('.block[data-id="5"]').waitFor();
    await page.getByRole("button", { name: "後一天" }).click();
    await page.locator('.block[data-id="1"]').waitFor();
    server.push({ type: "updated", booking: { id: 4, room: "seoul", title: "一對一", date: "2026-12-04", start: "09:00", end: "09:30", owner: "azhe", bookedFor: null, version: 2 } });
    await page.waitForTimeout(400);
    shown.push((await page.locator(".block").allInnerTexts()).join("、"));
    console.log(`${name}：標題「${await page.locator("#date").innerText()}」，格子「${shown.at(-1)}」`);
  });
}
console.log("-- 開發版加上 StrictMode，剛打開頁面");
const strict: number[] = [];
for (const [name, overlays] of VERSIONS) {
  await stage({ overlays: ["ch17/strict", ...overlays], mode: "development" }, async ({ page, server }) => {
    await page.locator('.block[data-id="5"]').waitFor();
    await page.waitForTimeout(200);
    strict.push(server.live());
    console.log(`${name}：連線 ${server.live()} 條`);
  });
}
check("v1 換 4 天累積 5 條，補上清理後只有 1 條", live.join() === "5,1,1");
check("只有拿掉日期的版本從頭到尾只開一次", opened.join() === "5,5,1");
check("v1 一次變動重抓 5 次", refetch.join() === "5,1,1");
check("v1 換到第 6 天，請求送不出去", stuck.join() === "0,1,1", stuck.join());
check("連線佔滿之後，連第二個分頁都打不開", tabs.join() === "2 秒內打不開,打得開,打得開");
check("v1 的舊訂閱會把別天的預約蓋上來", shown[0]!.includes("專案週報") && shown[1]!.includes("週會"));
check("StrictMode 一打開就看得出 v1 沒有清理", strict.join() === "2,1,1");
finish();
