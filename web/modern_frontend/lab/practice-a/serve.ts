// 不打包的開發伺服器：瀏覽器要 .ts，就把型別剝掉再送出去。改完存檔，重新整理就看得到。
// 用法：node practice-a/serve.ts [practice-a/my-board] [--latency 毫秒] [--seed normal|large] [--port 5174]
import fs from "node:fs";
import { stripTypeScriptTypes } from "node:module";
import path from "node:path";
import { start, type Options, type Running } from "../server/api.ts";
import type { Seed } from "../server/data.ts";

export const LAB = path.resolve(import.meta.dirname, "..");
process.removeAllListeners("warning"); // stripTypeScriptTypes 仍是實驗性 API，每次都會印警告

/** 開假後端，順便提供 lab/ 底下的檔案。回傳的 page 是這塊板子的網址。 */
export async function serve(dir: string, opts: Omit<Options, "publicDir"> = {}): Promise<Running & { page: string }> {
  const full = path.resolve(dir), rel = path.relative(LAB, full).split(path.sep).join("/");
  if (rel.startsWith("..")) throw new Error("目錄要放在 lab/ 裡面，瀏覽器才拿得到 shared/domain.ts");
  if (!fs.existsSync(path.join(full, "index.html"))) throw new Error(`${rel}/ 裡沒有 index.html`);
  const server = await start({
    ...opts, publicDir: LAB,
    async handler(req, res) {
      if (await opts.handler?.(req, res)) return true;
      const p = decodeURIComponent(new URL(req.url ?? "/", "http://x").pathname), file = path.join(LAB, p);
      if (!p.endsWith(".ts") || !file.startsWith(LAB + path.sep) || !fs.existsSync(file)) return false;
      let code: string;
      try { code = stripTypeScriptTypes(fs.readFileSync(file, "utf8")); }
      catch (e) { code = `throw new SyntaxError(${JSON.stringify(`${p}：${(e as Error).message}`)});`; }
      res.writeHead(200, { "content-type": "text/javascript; charset=utf-8", "cache-control": "no-store" });
      res.end(code);
      return true;
    },
  });
  return { ...server, page: `${server.url}/${rel}/` };
}

if (import.meta.main) {
  const arg = (k: string, d: string) => { const i = process.argv.indexOf(`--${k}`); return i > 0 ? (process.argv[i + 1] ?? d) : d; };
  const dir = process.argv[2] && !process.argv[2].startsWith("--") ? process.argv[2] : "practice-a/my-board";
  const s = await serve(dir, { port: Number(arg("port", "5174")), latency: Number(arg("latency", "0")), seed: arg("seed", "normal") as Seed });
  console.log(`排程板：${s.page}（Ctrl-C 結束）`);
}
