// 取向二：不水合。伺服器產生完整的 HTML，瀏覽器只拿到一小段沒有框架的程式。
import path from "node:path";
import type { Open } from "../contract.ts";
import { bundle, loadModule } from "../kit.ts";
import { parsePeople, toPublic } from "../hydrate/public.ts";
import type { PageData } from "./src/page.tsx";

const SORRY = '<!doctype html><html lang="zh-Hant-TW"><meta charset="utf-8"><title>暫時打不開</title><h1>會議室介紹暫時打不開</h1><p>請過幾分鐘再試一次。</p></html>';

export const open: Open = async ({ load, mode }) => {
  const client = await bundle(path.join(import.meta.dirname, "src/filter.ts"), mode);
  const { html } = await loadModule<{ html: (data: PageData) => string }>(path.join(import.meta.dirname, "src/page.tsx"));

  return {
    publicDir: client.publicDir,
    async handler(req, res) {
      const url = new URL(req.url ?? "/", "http://localhost");
      if (url.pathname !== "/rooms") return false;
      let status = 200, body: string;
      try { body = html({ ...toPublic(await load()), people: parsePeople(url.searchParams.get("people")), css: client.css, js: client.js }); }
      catch { status = 500; body = SORRY; } // 原因該送到記錄系統，不該給訪客看
      res.writeHead(status, { "content-type": "text/html; charset=utf-8" });
      res.end(body);
      return true;
    },
  };
};
