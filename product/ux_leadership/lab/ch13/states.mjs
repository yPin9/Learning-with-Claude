// 「我的預約」的四種樣子：讀取中、沒有資料、讀不到、取消被拒絕。新舊版各看一次。
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const browser = await chromium.launch();
for (const dir of ["app/public", "ch12/public", "ch13/public"]) {
  const srv = await start({ publicDir: dir, latency: 0 });
  const see = async (setup, after) => {
    const page = await browser.newPage();
    await page.request.post(srv.url + "/api/reset");
    await setup(page);
    await page.goto(srv.url + "/mine.html", { waitUntil: "domcontentloaded" });
    await page.waitForTimeout(300);
    if (after) await after(page);
    // 去掉標題與表頭，剩下的才是「這個狀態說了什麼」
    const text = await page.evaluate(() => [...document.querySelectorAll("#msg, #empty, #rows")].filter((e) => e.checkVisibility()).map((e) => e.innerText.replace(/\s+/g, " ").trim()).filter(Boolean).join("｜"));
    await page.close();
    return text || "（空白）";
  };
  const api = (page, reply) => page.route(/\/api\/bookings\?owner/, reply);
  console.log(dir);
  console.log("  讀取中  ", await see((p) => api(p, () => {})));
  console.log("  沒有預約", await see((p) => api(p, (r) => r.fulfill({ json: [] }))));
  console.log("  讀不到  ", await see((p) => api(p, (r) => r.fulfill({ status: 500, json: { code: "E-5000" } }))));
  if (dir !== "app/public") console.log("  取消被拒", await see(async (p) => { // 清單上出現一筆 bob 的預約
    await api(p, (r) => r.fulfill({ json: [{ id: 2, room: "tokyo", title: "客戶簡報", date: "2026-12-03", start: "14:00", end: "16:00", owner: "bob" }] }));
    await p.clock.install();
  }, async (p) => {
    await p.clock.runFor(500); // 假時鐘也管得到頁面裡的計時器
    await p.locator("#rows button").click(); await p.mouse.move(0, 0); await p.evaluate(() => document.activeElement.blur());
    const done = p.waitForResponse((r) => r.request().method() === "DELETE");
    await p.clock.runFor(11_000); await done; await new Promise((ok) => setTimeout(ok, 200));
  }));
  await srv.close();
}
await browser.close();
