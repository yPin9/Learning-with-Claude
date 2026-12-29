// 1. 把排程板 v1 直接丟給 renderToString；2. renderToString 遇到還沒好的資料；3. 串流分幾段送出。
import "./env.ts";
import { Writable } from "node:stream";
import { createElement, type ComponentType } from "react";
import { renderToPipeableStream, renderToString } from "react-dom/server";
import { loadServer } from "../tools/build.ts";
import { getBoard, getUsage, type ServerModule } from "./ssr.ts";

const v1 = await loadServer<{ App: ComponentType }>("src/App.tsx");
const html = renderToString(createElement(v1.App));
const count = (s: string, re: RegExp) => (s.match(re) ?? []).length;
console.log(`[v1 直接 renderToString] 標題 ${count(html, /<h1>/g)} 個、會議室 ${count(html, /data-room=/g)} 列、預約 ${count(html, /data-id=/g)} 筆`);

const app = await loadServer<ServerModule>("src/server.tsx", { root: "ch31" });
const board = await getBoard("2026-12-02");
const pick = (s: string, from: string, to: string) => s.slice(s.indexOf(from), s.indexOf(to) + to.length);
const once = renderToString(app.page(board, () => getUsage(0)));
console.log("\n[renderToString，使用率還沒算好]");
console.log(pick(once, '<ul id="rooms">', "</li>") + "…");
console.log(once.match(/<!--\$.*?<!--\/\$-->/s)?.[0] ?? "沒有邊界標記");

console.log("\n[renderToPipeableStream，同一頁]");
const usage = getUsage(600), t0 = performance.now();
let n = 0;
await new Promise<void>((done, fail) => {
  const { pipe } = renderToPipeableStream(app.page(board, () => usage), { onShellReady: () => void pipe(out), onShellError: fail });
  const out = new Writable({
    write(chunk, _e, next) {
      const s = String(chunk);
      const what = [["<h1>", "標題"], ['id="rooms"', "會議室"], ['id="wait"', "「計算中」"], ['id="usage"', "使用率"], ["$RC(", "換上去的指令"]].filter(([k]) => s.includes(k!)).map(([, v]) => v);
      if (!what.length) what.push(s);
      console.log(`第 ${++n} 段（${performance.now() - t0 < 500 ? "馬上" : "使用率算好之後"}）：${what.join("、")}`);
      if (s.includes("$RC(")) console.log("  " + pick(s, "<div hidden", 'id="usage">') + "…");
      if (s.includes("$RC(")) console.log("  …" + s.slice(s.lastIndexOf("$RC(")));
      next();
    },
    final(cb) { cb(); done(); },
  });
});
if (n < 2) throw new Error("沒有分段送出，這次量測無效");
