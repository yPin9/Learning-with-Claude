// 排程板打包後的 HTML 長什麼樣？腳本慢 600 毫秒時，使用者先看到什麼？順便看解析器怎麼修補寫錯的標籤。
import fs from "node:fs";
import path from "node:path";
import { stage } from "../tools/stage.ts";

await stage({ open: null }, async ({ page, built, url }) => {
  const html = fs.readFileSync(path.join(built.dir, "index.html"), "utf8");
  for (const line of html.match(/<script.*|<link.*|<div id="root".*/g) ?? []) console.log(line.trim());
  await page.route("**/*.js", async (route) => { await new Promise((r) => setTimeout(r, 600)); await route.continue(); });
  await page.goto(url, { waitUntil: "commit" });
  await page.waitForTimeout(300);
  console.log(`腳本還在下載：內文「${(await page.locator("body").innerText()).trim()}」`);
  await page.locator(".block").first().waitFor();
  const t = await page.evaluate(() => {
    const js = performance.getEntriesByType("resource").find((r) => r.name.endsWith(".js")) as PerformanceResourceTiming | undefined;
    const api = performance.getEntriesByType("resource").find((r) => r.name.includes("/api/bookings")) as PerformanceResourceTiming | undefined;
    const fcp = performance.getEntriesByName("first-contentful-paint")[0];
    return js && api && fcp ? { js: js.responseEnd, api: api.startTime, fcp: fcp.startTime } : null;
  });
  if (!t) throw new Error("沒有錄到腳本、API 或首次繪製，量測無效");
  console.log(`首次繪製在腳本下載${t.fcp > t.js ? "之後" : "之前"}；第一個預約請求在腳本下載${t.api > t.js ? "之後" : "之前"}`);
  const fixed = await page.evaluate(() => new DOMParser().parseFromString("<p>Tokyo<div>空檔</div></p>", "text/html").body.innerHTML);
  console.log(`寫的是 <p>Tokyo<div>空檔</div></p>\n得到的 ${fixed}`);
});
