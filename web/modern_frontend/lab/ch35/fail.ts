// 切出去的檔案載不到時會怎樣：lazy 的重試、斷線後重按、部署後舊檔消失、誤把 HTML 當程式回傳。
import fs from "node:fs";
import path from "node:path";
import type { Page } from "@playwright/test";
import { start } from "../server/api.ts";
import { buildApp, type Built } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage, withBrowser } from "../tools/stage.ts";

const isReport = (url: string) => /report-[\w-]+\.js$/i.test(url);
const failed = (page: Page) => page.locator("#report-failed").innerText().then((t) => t.split("，")[0]);

await stage({ root: "ch35/lazy" }, async ({ page }) => {
  let asked = 0;
  page.on("request", (r) => { if (isReport(r.url())) asked++; });
  await page.route((u) => isReport(u.pathname), (r) => r.abort());
  await page.getByRole("button", { name: "打開" }).click();
  await page.locator("#outside button").waitFor(); await page.locator("#renew button").waitFor();
  await page.unrouteAll();
  const before = asked;
  await page.locator("#outside button").click(); await page.waitForTimeout(300);
  const outside = await page.locator("#outside").innerText(), used = asked - before;
  await page.locator("#renew button").click();
  await page.locator("#renew p").waitFor({ timeout: 5000 }).catch(() => {}); // 等到內容出現，沒出現就照實印出當時的畫面
  const renew = await page.locator("#renew").innerText();
  console.log(`網路恢復後按「再試一次」\n  lazy 放在最外層：畫面「${outside}」，重新下載 ${used} 次\n  重試時換一個新的 lazy：畫面「${renew}」，重新下載 ${asked - before - used} 次`);
  check("lazy 會記住失敗", outside === "再試一次" && used === 0 && renew === "報表內容");
});

const app = await buildApp({ overlays: ["ch35/app"] });
/** 模擬改版：報表多一行，其餘不變。 */
const next = await buildApp({ overlays: ["ch35/app"], plugins: [{ name: "edit", enforce: "pre", transform: (code, id) => (id.endsWith("/report.ts") ? code.replace("會議室使用率", "會議室使用率（含午休）") : null) }] });
const find = (b: Built) => b.assets.find((a) => isReport(`/${a.name}`))!.name;
try {
  await stage({ built: app }, async ({ page, errors }) => {
    await page.locator(".block").first().waitFor();
    await page.route((u) => isReport(u.pathname), (r) => r.abort());
    await page.locator("#report").click();
    console.log(`\n斷線時按報表：「${await failed(page)}」`);
    await page.unrouteAll();
    await page.locator("#report").click();
    const text = await page.locator("#report-text").innerText();
    console.log(`網路恢復再按：「${await page.locator("#report-date").innerText()}」${text.split("\n").slice(1).join("、").replaceAll("\t", " ")}`);
    await page.getByRole("button", { name: "後一天" }).click();
    await page.getByText("週會").first().waitFor();
    console.log(`打開著換到後一天：「${await page.locator("#report-date").innerText()}」${(await page.locator("#report-text").innerText()).split("\n").slice(1).join("、").replaceAll("\t", " ")}`);
    check("失敗會說，恢復後不用重新整理", text.includes("Taipei") && errors.length === 0, errors.join("；"));
    check("報表跟著日期走", (await page.locator("#report-date").innerText()).includes("3日") && (await page.locator("#report-text").innerText()) !== text);
  });

  console.log(`\n改版前後的檔名：${find(app)} → ${find(next)}`);
  type Host = "刪掉舊檔" | "找不到就回 index.html" | "舊檔多留一版";
  const outcome: Record<string, string> = {};
  for (const host of ["刪掉舊檔", "找不到就回 index.html", "舊檔多留一版"] as Host[]) {
    let live = app;
    // 靜態檔由這裡決定要給哪一版；/api 交回給假後端。
    const server = await start({ handler(req, res) {
      const p = new URL(req.url ?? "/", "http://x").pathname;
      if (p.startsWith("/api/")) return false;
      const name = p === "/" ? "index.html" : p.slice(1), tries = [path.join(live.dir, name), ...(host === "舊檔多留一版" ? [path.join(app.dir, name)] : [])];
      const file = tries.find((f) => fs.existsSync(f)) ?? (host === "找不到就回 index.html" ? path.join(live.dir, "index.html") : null);
      if (!file) { res.writeHead(404); res.end(); return true; }
      res.writeHead(200, { "content-type": file.endsWith(".js") ? "text/javascript" : file.endsWith(".css") ? "text/css" : "text/html" });
      res.end(fs.readFileSync(file));
      return true;
    } });
    try {
      await withBrowser(async (browser) => {
        const page = await browser.newPage(), errors: string[] = [];
        page.setDefaultTimeout(8000);
        page.on("console", (m) => { if (m.type() === "error") errors.push(m.text().replace(/https?:\/\/[^\s]+/g, "…")); });
        await page.goto(server.url); await page.locator(".block").first().waitFor();
        live = next; // 部署新版，這個分頁還開著
        await page.locator("#report").click();
        await page.locator("#report-text, #report-failed").first().waitFor();
        const first = (await page.locator("#report-text").count()) ? "報表打開了，用的是舊版" : `「${await failed(page)}」`;
        await page.reload(); await page.locator(".block").first().waitFor();
        await page.locator("#report").click();
        const after = (await page.locator("#report-text").innerText()).split("\n")[0]!;
        outcome[host] = first;
        console.log(`${host}\n  沒重新整理就按報表：${first}\n  重新整理之後：「${after}」\n  主控台：${[...new Set(errors)].join("；") || "沒有錯誤"}`);
      });
    } finally { await server.close(); }
  }
  check("只有保留舊檔時，開著的分頁不受影響", outcome["舊檔多留一版"]!.startsWith("報表打開") && outcome["刪掉舊檔"]!.startsWith("「") && outcome["找不到就回 index.html"]!.startsWith("「"));
} finally { app.cleanup(); next.cleanup(); }
finish();
