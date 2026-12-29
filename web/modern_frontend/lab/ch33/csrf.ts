// 怡君登入著預約系統，又打開了別人的網頁。那一頁替怡君送出一張表單，會成功嗎？兩個網站都在本機。
import http from "node:http";
import type { AddressInfo } from "node:net";
import { buildRsc } from "../tools/rsc.ts";
import { withBrowser } from "../tools/stage.ts";
import { fileId } from "./ids.ts";
import { serve } from "./serve.ts";

declare global { var __reset: () => void; }
const app = await buildRsc("ch33/site", ["ch33/fixed"]); // 三道門都有的版本：身分是真的，只是不是本人的意思
const id = fileId(app);
let target = "";
const other = http.createServer((_, res) => {
  res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
  res.end(`<form method="post" enctype="multipart/form-data" action="${target}/"><input type="hidden" name="$ACTION_ID_${id}#cancelBooking"><input type="hidden" name="id" value="6"><button>領取優惠</button></form>`);
});
await new Promise<void>((ok) => other.listen(0, "127.0.0.1", ok));
const port = (other.address() as AddressInfo).port;
const FROM = { "完全無關的網站": `http://localhost:${port}`, "同公司的另一個網站": `http://127.0.0.1:${port}` };

const rows: string[][] = [];
await withBrowser(async (browser) => {
  for (const [label, opts] of [["cookie 沒寫 SameSite", {}], ["SameSite=Lax", { sameSite: "Lax" }], ["SameSite=Lax＋來源檢查", { sameSite: "Lax", checkOrigin: true }]] as const) {
    const site = await serve(app, opts);
    target = site.url;
    const row: string[] = [label];
    for (const from of Object.values(FROM)) {
      globalThis.__reset();
      const context = await browser.newContext(), page = await context.newPage();
      await page.goto(`${site.url}/login?as=yijun`);
      if (!(await page.textContent("#hello"))?.includes("怡君")) throw new Error("沒有登入成功，實驗無效");
      await page.goto(from);
      const [r] = await Promise.all([page.waitForResponse((x) => x.request().method() === "POST"), page.click("button")]);
      await page.goto(site.url);
      const left = await page.locator('[data-id="6"]').count();
      row.push(`${r.status()}，${left ? "預約還在" : "預約被取消"}`);
      await context.close();
    }
    // 自己的頁面不能被誤擋
    globalThis.__reset();
    const page = await browser.newPage();
    await page.goto(`${site.url}/login?as=yijun`);
    await Promise.all([page.waitForResponse((x) => x.request().method() === "POST"), page.locator('[data-id="6"] form button').click()]);
    await page.goto(site.url);
    row.push((await page.locator('[data-id="6"]').count()) ? "壞了" : "正常");
    rows.push(row);
    await page.close();
    await site.close();
  }
});
other.close();
app.cleanup();
console.log(["", ...Object.keys(FROM), "自己的頁面按取消"].join("｜"));
for (const r of rows) console.log(r.join("｜"));
if (rows.some((r) => r[3] !== "正常") || !rows[1]![2]!.includes("被取消") || !rows[2]![2]!.includes("還在")) throw new Error("結果和正文寫的不同");
