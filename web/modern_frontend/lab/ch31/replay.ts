// 使用者動作比程式早到時會怎樣？兩個時機：整包 JavaScript 還沒到／外殼已水合，但這一塊的程式還沒到。
import "./env.ts";
import type { Page } from "@playwright/test";
import type { ReactNode } from "react";
import { renderToPipeableStream } from "react-dom/server";
import { buildApp, loadServer } from "../tools/build.ts";
import { stage } from "../tools/stage.ts";

declare global { var __log: string[]; var __open: () => void; }
const { app } = await loadServer<{ app: () => ReactNode }>("src/server.tsx", { root: "ch31/replay" });
const built = await buildApp({ root: "ch31/replay" });
const js = "/" + built.assets.find((a) => a.name.endsWith(".js"))!.name;

const ACTIONS: [string, (p: Page) => Promise<unknown>, string][] = [
  ["點按鈕", (p) => p.click("#click"), "click"],
  ["打字 to", (p) => p.locator("#type").pressSequentially("to"), "change"],
  ["滑鼠移進來", (p) => p.hover("#hover"), "mouseenter"],
  ["焦點移進來", (p) => p.focus("#focus"), "focus"],
  ["表單 onSubmit", (p) => p.click("#handler button"), "submit"],
  ["表單 action", async (p) => { await p.fill('#action input', "面談"); await p.click("#action button"); }, "action 面談"],
];
const result: string[][] = ACTIONS.map(([name]) => [name]);
for (const when of ["整包沒到", "這一塊沒到"] as const) {
  let release = () => {};
  await stage({
    built, open: null, init: "globalThis.__log = []",
    server: { handler: async (req, res) => {
      if (req.url === js && when === "整包沒到") await new Promise<void>((r) => { release = r; }); // 扣住腳本
      if (!/^\/(\?.*)?$/.test(req.url!)) return false;
      const { pipe } = renderToPipeableStream(app(), { bootstrapModules: [js], onAllReady() { res.writeHead(200, { "content-type": "text/html; charset=utf-8" }); pipe(res); } });
      return true;
    } },
  }, async ({ page, url }) => {
    for (const [i, [, act, want]] of ACTIONS.entries()) {
      await page.goto("about:blank");
      await page.goto(url, { waitUntil: "commit" });
      await page.locator("#action button").waitFor();
      if (when === "這一塊沒到") await page.waitForFunction(() => document.documentElement.dataset.shell === "yes");
      let reloaded = false;
      const nav = (f: { url: () => string }) => { if (f.url() !== `${url}/`) reloaded = true; };
      page.on("framenavigated", nav);
      await act(page);
      await page.waitForTimeout(100);
      const early = await page.evaluate(() => __log.length).catch(() => 0);
      if (early) throw new Error("程式還沒到就有人處理了，實驗設定有誤");
      release();
      await page.waitForFunction(() => document.documentElement.dataset.shell === "yes");
      await page.evaluate(() => __open());
      await page.waitForTimeout(150);
      const r = await page.evaluate(() => ({ log: __log.join("、"), value: document.querySelector<HTMLInputElement>("#type")!.value, state: document.querySelector("#state")!.textContent }));
      page.off("framenavigated", nav);
      const typed = want === "change" ? `（輸入框「${r.value}」、state「${r.state}」）` : "";
      result[i]!.push((reloaded ? "整頁重新載入" : r.log.includes(want) ? "補做了" : "消失") + typed);
      if (process.env.DEBUG) console.log(when, want, r, reloaded);
    }
  });
}
console.log("動作｜整包 JavaScript 沒到｜外殼已水合，這一塊沒到");
for (const r of result) console.log(r.join("｜"));
built.cleanup();
