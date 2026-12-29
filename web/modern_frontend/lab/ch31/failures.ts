// 伺服器端的四種狀況：外殼出錯、慢的那塊出錯、慢的那塊逾時、兩個人同時來。
import "./env.ts";
import type { ServerResponse } from "node:http";
import { createElement, type ReactNode } from "react";
import { browser as browserOnly } from "react-dom";
import { renderToPipeableStream, renderToString } from "react-dom/server";
import { buildApp, loadServer } from "../tools/build.ts";
import { stage } from "../tools/stage.ts";
import { getBoard, getUsage, script, type ServerModule } from "./ssr.ts";
import type { Usage } from "./src/data.ts";

const app = await loadServer<ServerModule>("src/server.tsx", { root: "ch31" });
const built = await buildApp({ root: "ch31" });
const board = await getBoard("2026-12-02"), usage = await getUsage(0);
const src = script(built);
const later = <T,>(ms: number, fn: () => T) => new Promise<T>((ok, no) => setTimeout(() => { try { ok(fn()); } catch (e) { no(e); } }, ms));
const Broken = (): ReactNode => { throw new Error("會議室資料壞了"); };

let notes: string[] = [];
function send(res: ServerResponse, node: ReactNode, limit = 10_000): void {
  const { pipe, abort } = renderToPipeableStream(node, {
    bootstrapModules: [src],
    onShellReady() { res.writeHead(200, { "content-type": "text/html; charset=utf-8" }); pipe(res); },
    onShellError() { res.writeHead(500, { "content-type": "text/html; charset=utf-8" }); res.end("<h1>現在打不開，請稍後再試</h1>"); },
    onError: (e) => { notes.push(`onError：${e instanceof Error ? e.message : e}`); },
    onBrowserBailout: (e) => { notes.push(`onBrowserBailout：${e instanceof Error ? e.cause : e}`); },
  });
  const timer = setTimeout(() => abort(browserOnly("使用率超過 0.4 秒")), limit);
  res.on("close", () => { clearTimeout(timer); abort(); }); // 送完或使用者離開，都不必再算
}

await stage({
  built, open: null,
  server: { handler: (req, res) => {
    if (req.url === "/api/usage") { res.writeHead(200, { "content-type": "application/json" }); res.end(JSON.stringify(usage)); return true; }
    if (req.url === "/shell") send(res, createElement(Broken));
    else if (req.url === "/late") { const p = later(300, (): Usage => { throw new Error("統計服務沒回應"); }); send(res, app.page(board, () => p)); }
    else if (req.url === "/slow") { const p = later(1500, () => usage); send(res, app.page(board, () => p), 400); }
    else return false;
    return true;
  } },
}, async ({ page, url }) => {
  for (const [path, name] of [["/shell", "外殼出錯"], ["/late", "慢的那塊出錯"], ["/slow", "慢的那塊逾時"]] as const) {
    notes = [];
    const r = await page.goto(url + path);
    await page.waitForTimeout(300);
    const seen = await page.evaluate(() => document.querySelector("#usage li")?.textContent ?? document.querySelector("#wait")?.textContent ?? document.querySelector("h1")?.textContent);
    console.log(`${name}｜HTTP ${r!.status()}｜${notes.join("、") || "沒有回報"}｜最後看到「${seen}」`);
  }
});
built.cleanup();

let current = ""; // 錯誤示範：模組變數在伺服器上只有一份，所有請求共用
const Hello = ({ name }: { name?: string }) => createElement("p", null, `你好，${name ?? current}`);
const render = async (name: string, ms: number, safe: boolean) => {
  current = name;
  await later(ms, () => {}); // 等資料庫
  return renderToString(createElement(Hello, safe ? { name } : {}));
};
const pair = (safe: boolean) => Promise.all([render("怡君", 50, safe), render("Kevin", 10, safe)]);
const [wrong, right] = [await pair(false), await pair(true)];
console.log(`模組變數：怡君收到 ${wrong[0]}，Kevin 收到 ${wrong[1]}`);
console.log(`用 props：怡君收到 ${right[0]}，Kevin 收到 ${right[1]}`);
if (!wrong[0].includes("Kevin") || !right[0].includes("怡君")) throw new Error("結果和正文寫的不同");
