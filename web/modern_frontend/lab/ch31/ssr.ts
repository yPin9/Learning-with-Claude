// 伺服器端渲染的三種送法。直接執行會開一台可以用瀏覽器看的伺服器：node ch31/ssr.ts [ssr|stream|late]
import "./env.ts";
import type { IncomingMessage, ServerResponse } from "node:http";
import { Transform } from "node:stream";
import type { ReactNode } from "react";
import { renderToPipeableStream } from "react-dom/server";
import { seedData, ROOMS } from "../server/data.ts";
import { CLOSE, OPEN, toMinutes } from "../shared/domain.ts";
import { buildApp, loadServer, type Built } from "../tools/build.ts";
import type { Board, Usage } from "./src/data.ts";
import type { LoadUsage } from "./src/Page.tsx";

export type ServerModule = { page: (board: Board, loadUsage: LoadUsage) => ReactNode };
export type Mode = "csr" | "ssr" | "stream" | "late";
export const WAIT = { board: 100, usage: 2500 }; // 假設的查詢時間：今天的預約很快，整週統計很慢
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

const { bookings } = seedData("normal");
export async function getBoard(date: string): Promise<Board> {
  await sleep(WAIT.board);
  return { date, rooms: ROOMS, bookings: bookings.filter((b) => b.date === date) };
}
export async function getUsage(wait = WAIT.usage): Promise<Usage> {
  await sleep(wait);
  const minutes = (room: string) => bookings.filter((b) => b.room === room).reduce((n, b) => n + toMinutes(b.end) - toMinutes(b.start), 0);
  return ROOMS.map((r) => ({ room: r.name, percent: Math.round((minutes(r.id) / ((CLOSE - OPEN) * 5)) * 100) }));
}

export const script = (built: Built) => {
  const js = built.assets.filter((a) => a.name.endsWith(".js"));
  if (js.length !== 1) throw new Error(`預期剛好一個 JavaScript 檔，實際 ${js.length} 個`);
  return `/${js[0]!.name}`;
};

/** 做成假後端的 handler：處理 / 與兩支給 CSR 用的 API，其餘交還給假後端送靜態檔。 */
export function handler(mode: Mode, built: Built, server: ServerModule) {
  return async (req: IncomingMessage, res: ServerResponse): Promise<boolean> => {
    const json = (v: unknown) => { res.writeHead(200, { "content-type": "application/json" }); res.end(JSON.stringify(v)); return true; };
    if (req.url === "/api/board") return json(await getBoard("2026-12-02"));
    if (req.url === "/api/usage") return json(await getUsage());
    if (req.url !== "/" || mode === "csr") return false;

    const src = script(built);
    const usage = getUsage(); // 兩件查詢同時開始，不要排成一列
    const board = await getBoard("2026-12-02");
    const ready = mode === "ssr" ? await usage : usage;
    await new Promise<void>((shellDone, failed) => {
      const { pipe } = renderToPipeableStream(server.page(board, () => ready), {
        ...(mode === "late" ? {} : { bootstrapModules: [src] }),
        onShellReady() {
          res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
          if (mode === "late") pipe(intoHead(`<script type="module" src="${src}"></script>`)).pipe(res);
          else pipe(res);
          shellDone();
        },
        onShellError: failed,
      });
    });
    return true;
  };
}

/** 模仿常見的 HTML 樣板：把腳本標籤寫在 <head>。 */
const intoHead = (tag: string) => new Transform({
  transform(chunk, _enc, done) { done(null, String(chunk).replace("</head>", `${tag}</head>`)); },
});

if (import.meta.main) {
  const { start } = await import("../server/api.ts");
  const mode = (process.argv[2] ?? "stream") as Mode;
  const built = await buildApp({ root: "ch31", overlays: mode === "csr" ? ["ch31/csr"] : [] });
  const s = await start({ port: 8731, publicDir: built.dir, handler: handler(mode, built, await loadServer<ServerModule>("src/server.tsx", { root: "ch31" })) });
  console.log(`${mode}：${s.url}（Ctrl-C 結束）`);
}
