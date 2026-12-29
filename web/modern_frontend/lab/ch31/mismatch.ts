// 伺服器在台北、瀏覽器在洛杉磯而且螢幕很窄，同一個元件算出來會一樣嗎？開發版與正式版各跑一次。
// 用法：node ch31/mismatch.ts production|development（React 在載入時決定版本，所以一個程序只能跑一種）
import type { ReactNode } from "react";
import { buildApp, loadServer } from "../tools/build.ts";
import { stage } from "../tools/stage.ts";

declare global { var __errors: string[]; var __server: Set<Element>; }
const mode = process.argv[2] === "development" ? "development" : "production";
process.env.NODE_ENV = mode;
process.env.TZ = "Asia/Taipei";
const { renderToString } = await import("react-dom/server");
const { createElement } = await import("react");
const { Card, CASES } = await loadServer<{ Card: (p: { name: string }) => ReactNode; CASES: Record<string, { title: string }> }>("src/cases.tsx", { root: "ch31/mismatch", mode });
const built = await buildApp({ root: "ch31/mismatch", mode });
const { readFileSync } = await import("node:fs");
const shell = readFileSync(`${built.dir}/index.html`, "utf8");

console.log(`[${mode}]｜HTML 裡｜水合之後｜沿用的元素｜回報`);
const errors: Record<string, string[]> = {};
await stage({
  built, open: null, init: "localStorage.setItem('draft', '帶投影片')",
  context: { timezoneId: "America/Los_Angeles", viewport: { width: 400, height: 700 } },
  server: { handler: (req, res) => {
    const name = new URL(req.url!, "http://x").searchParams.get("case");
    if (!name) return false;
    res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
    res.end(shell.replace("<!--ssr-->", () => renderToString(createElement(Card, { name }))));
    return true;
  } },
}, async ({ page, url, errors: logged }) => {
  const look = (s: string) => { // 從 HTML 字串或畫面抓出「文字＋class＋data-x」
    const m = s.match(/<b ([^>]*)>(.*?)<\/b>/s);
    if (!m) throw new Error(`找不到 #out：${s}`);
    return [m[2], m[1]!.match(/class="([^"]*)"/)?.[1], m[1]!.match(/data-x="([^"]*)"/)?.[1]?.replace(/^f-.*/, "f-亂數")].filter(Boolean).join(" ");
  };
  for (const [name, { title }] of Object.entries(CASES)) {
    logged.length = 0;
    const html = renderToString(createElement(Card, { name }));
    await page.goto(`${url}/?case=${name}`);
    await page.waitForTimeout(150);
    const now = await page.evaluate(() => ({
      html: document.querySelector("#out")!.outerHTML,
      all: document.querySelectorAll("#root *").length, kept: [...document.querySelectorAll("#root *")].filter((e) => __server.has(e)).length, errors: __errors,
    }));
    errors[name] = [...now.errors, ...logged];
    const report = now.errors.length ? `復原 ${now.errors.length} 次` : logged.length ? "主控台警告" : "沒有";
    console.log([title, look(html), look(now.html), `${now.kept}/${now.all}`, report].join("｜"));
  }
});
built.cleanup();
const first = (s: string | undefined) => (s ?? "（沒有）").split(/\. |;|\n/)[0]!;
console.log(`時區那一列的訊息：${first(errors.zone?.[0])}`);
if (mode === "development") console.log(`亂數那一列的訊息：${first(errors.randomId?.[0])}`);
if (!errors.zone?.length) throw new Error("時區例子應該要回報不一致");
if (errors.zoneFixed!.length + errors.stableId!.length + errors.widthStore!.length + errors.draftBrowser!.length) throw new Error("修好的版本不該有回報");
