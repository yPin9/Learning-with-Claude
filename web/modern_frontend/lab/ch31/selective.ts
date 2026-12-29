// 三塊內容的程式都到了，正在依序水合。這時點最後一塊，順序會變嗎？
import "./env.ts";
import type { ReactNode } from "react";
import { renderToPipeableStream } from "react-dom/server";
import { buildApp, loadServer } from "../tools/build.ts";
import { stage } from "../tools/stage.ts";

declare global { var __log: string[]; }
const { app } = await loadServer<{ app: () => ReactNode }>("src/server.tsx", { root: "ch31/selective" });
const built = await buildApp({ root: "ch31/selective" });
const js = "/" + built.assets.find((a) => a.name.endsWith(".js"))!.name;
const orders: string[] = [];
await stage({
  built, open: null, init: "globalThis.__log = []",
  server: { handler: (req, res) => {
    if (req.url !== "/") return false;
    const { pipe } = renderToPipeableStream(app(), { bootstrapModules: [js], onAllReady() { res.writeHead(200, { "content-type": "text/html; charset=utf-8" }); pipe(res); } });
    return true;
  } },
}, async ({ page, url }) => {
  for (const click of [false, true]) {
    await page.goto(url, { waitUntil: "commit" });
    await page.waitForFunction(() => document.documentElement.dataset.shell === "yes");
    if (click) await page.click("#丙", { noWaitAfter: true });
    await page.waitForFunction(() => __log.filter((s) => s.endsWith("可以操作")).length === 3);
    orders.push((await page.evaluate(() => __log)).join(" → "));
    console.log(`${click ? "馬上點丙" : "沒有人點"}：${orders.at(-1)}`);
  }
});
built.cleanup();
if (orders[0] !== "甲 可以操作 → 乙 可以操作 → 丙 可以操作" || !/^丙|^甲 可以操作 → 丙/.test(orders[1]!)) { console.log("順序和正文寫的不同"); process.exitCode = 1; }
