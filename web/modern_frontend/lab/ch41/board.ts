// 替排程板裝上嚴格的 CSP：先只報告，再執行，最後換成靜態檔案用的版本。
import fs from "node:fs";
import path from "node:path";
import type { Page } from "@playwright/test";
import { pwa } from "../ch40/pwa.ts";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage, type Stage } from "../tools/stage.ts";
import { hashed } from "./static.ts";

const STACK = ["ch15", "ch16", "ch17", "ch18", "ch21", "ch22", "ch25"].map((c) => `${c}/app`);
const strict = (n: string) => `script-src 'nonce-${n}' 'strict-dynamic'; object-src 'none'; base-uri 'none'; require-trusted-types-for 'script'; report-uri /api/telemetry`;
const config = { html: { cspNonce: "__NONCE__" } };
type Violation = { "effective-directive": string; "blocked-uri": string; disposition: string; "script-sample": string };
const reports = (s: Stage) => s.server.reports.map((r) => (r as { "csp-report": Violation })["csp-report"]); // 這個端點在本實驗只收 CSP 報告
/** 走一遍主要流程：換日期、選時段、訂房、看報表。 */
async function use(page: Page): Promise<string> {
  await page.locator(".block").first().waitFor();
  await page.locator('[data-room="seoul"] [data-start="16:00"]').click();
  await page.locator("#title").fill("面談");
  await page.locator("#submit").click();
  await page.locator("#message", { hasText: "訂好了" }).waitFor();
  await page.locator("#report").click();
  return (await page.locator("#report-text").innerText()).replace(/\s+/g, " ");
}

console.log("-- 第一步：原本的程式，直接執行政策");
await stage({ overlays: STACK, config, server: { csp: strict } }, async (s) => {
  const text = await use(s.page), got = reports(s);
  check("主要流程照常", text.includes("Seoul 8%"), text);
  check("收到違規報告", got.length === 1, `${got[0]?.["effective-directive"]}，樣本 ${JSON.stringify(got[0]?.["script-sample"].replace(/\s/g, "").slice(0, 14))}`);
});

console.log("-- 第二步：關掉 zod 的試探");
const nonced = await buildApp({ overlays: [...STACK, "ch41/app"], config });
await stage({ built: nonced, server: { csp: strict } }, async (s) => {
  check("主要流程照常", (await use(s.page)).includes("Seoul 8%"));
  check("沒有違規", s.server.reports.length === 0 && s.errors.length === 0);
  // 假裝某個元件漏掉了：把會議主旨當 HTML 放進去
  const thrown = await s.page.evaluate(() => { try { document.querySelector("h1")!.innerHTML = '<img src=x onerror="globalThis.ran = [1]">'; return ""; } catch (e) { return (e as Error).name; } });
  await s.page.waitForTimeout(200);
  check("有漏洞時擋得住", thrown === "TypeError" && (await s.page.evaluate(() => globalThis.ran === undefined)), `丟出 ${thrown}`);
  check("也收得到報告", reports(s).length === 1, `${reports(s)[0]?.["script-sample"].slice(0, 32)}…`);
});

console.log("-- 只報告的模式：同一份政策，換一個標頭名稱");
const html = fs.readFileSync(path.join(nonced.dir, "index.html"), "utf8"); // 實驗用固定的 nonce，正式環境每次都要換
await stage({ built: nonced, server: { handler(req, res) {
  if (req.url !== "/") return false;
  res.writeHead(200, { "content-type": "text/html", "content-security-policy-report-only": strict("cmVwb3J0") }).end(html.replaceAll("__NONCE__", "cmVwb3J0"));
  return true;
} } }, async (s) => {
  await s.page.locator(".block").first().waitFor();
  await s.page.evaluate(() => { document.querySelector("h1")!.innerHTML = '<img src=x onerror="globalThis.ran = [1]">'; });
  await s.page.waitForTimeout(200);
  check("沒有擋，但有報告", (await s.page.evaluate(() => globalThis.ran !== undefined)) && reports(s).length > 0, `執行了；${reports(s).map((r) => `${r["effective-directive"]}（${r.disposition}）`).join("、")}`);
});
nonced.cleanup();

console.log("-- 靜態檔案：用雜湊，報表切成另一個檔案（疊上 ch35/app）");
for (const [name, list, opens] of [["名單只有入口檔", "entry", false], ["每個檔案都列，加上 import map", "every", true]] as const) {
  const h = hashed(list), built = await buildApp({ overlays: [...STACK, "ch35/app", "ch41/app"], plugins: [h.plugin] });
  await stage({ built, server: { csp: () => `${h.csp()}; report-uri /api/telemetry` } }, async (s) => {
    await s.page.locator(".block").first().waitFor();
    await s.page.locator("#report").click();
    const seen = s.page.locator("#report-text, #report-failed").first();
    await seen.waitFor();
    await s.page.waitForTimeout(200);
    const text = (await seen.innerText()).replace(/\s+/g, " ").slice(0, 24), got = reports(s).length;
    check(name, opens ? text.includes("%") && got === 0 : !text.includes("%") && got > 0, `按報表看到「${text}」，違規 ${got} 筆`);
  });
  built.cleanup();
}

console.log("-- 靜態檔案：用雜湊，連同 Ch 40 的 service worker");
for (const [name, extra] of [["直接疊上 ch40/app", []], ["註冊網址改由政策產生", ["ch41/worker"]]] as const) {
  const h = hashed(), built = await buildApp({ overlays: [...STACK, "ch40/app", "ch41/app", ...extra], plugins: [h.plugin, pwa()] });
  await stage({ built, server: { csp: () => `${h.csp()}; trusted-types board; style-src 'self'; connect-src 'self'; form-action 'self'; report-uri /api/telemetry` } }, async (s) => {
    await use(s.page);
    await s.page.waitForTimeout(300);
    const workers = await s.page.evaluate(async () => (await navigator.serviceWorker.getRegistrations()).length);
    check(name, workers === extra.length && reports(s).length === 1 - extra.length, `主要流程照常，service worker ${workers} 個，違規 ${reports(s).length} 筆`);
    if (!extra.length) return;
    const js = fs.readdirSync(path.join(built.dir, "assets")).find((f) => f.endsWith(".js"))!;
    fs.appendFileSync(path.join(built.dir, "assets", js), "\nglobalThis.ran = [1];");
    const context = await s.browser.newContext(), page = await context.newPage(); // 新的使用者，沒有快取
    await page.goto(s.url);
    await page.waitForTimeout(300);
    check("伺服器上的檔案被改過就不執行", (await page.evaluate(() => globalThis.ran === undefined)) && (await page.locator("#root").innerText()) === "", "頁面空白");
  });
  built.cleanup();
}
finish();
