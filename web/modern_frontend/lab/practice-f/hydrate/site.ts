// 取向一：整頁水合。伺服器用 React 產生 HTML，瀏覽器再載入同一份元件接手。
import path from "node:path";
import type { ReactNode } from "react";
import { bundle, loadModule } from "../kit.ts"; // 它會先把 React 固定成正式版，所以要排在 react-dom 前面
import { renderToPipeableStream } from "react-dom/server";
import type { Open } from "../contract.ts";
import { parsePeople, toPublic } from "./public.ts";
import type { PageData } from "./src/Page.tsx";

const SORRY = '<!doctype html><html lang="zh-Hant-TW"><meta charset="utf-8"><title>暫時打不開</title><h1>會議室介紹暫時打不開</h1><p>請過幾分鐘再試一次。</p></html>';

export const open: Open = async ({ load, mode }) => {
  const client = await bundle(path.join(import.meta.dirname, "src/main.tsx"), mode);
  const { page } = await loadModule<{ page: (data: PageData) => ReactNode }>(path.join(import.meta.dirname, "src/server.tsx"));

  return {
    publicDir: client.publicDir,
    async handler(req, res) {
      const url = new URL(req.url ?? "/", "http://localhost");
      if (url.pathname !== "/rooms") return false;
      try {
        // 這個請求需要的東西全部放在區域變數，不放模組層級
        const data: PageData = { ...toPublic(await load()), people: parsePeople(url.searchParams.get("people")), css: client.css };
        await new Promise<void>((done, failed) => {
          const { pipe } = renderToPipeableStream(page(data), {
            bootstrapModules: [client.js],
            onShellReady() { res.writeHead(200, { "content-type": "text/html; charset=utf-8" }); pipe(res); done(); },
            onShellError: failed,
          });
        });
      } catch {
        res.writeHead(500, { "content-type": "text/html; charset=utf-8" }); // 原因該送到記錄系統，不該給訪客看
        res.end(SORRY);
      }
      return true;
    },
  };
};
