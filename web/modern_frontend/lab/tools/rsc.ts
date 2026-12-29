// Server Components 的最小框架（Ch 32、33 用）。development 版的 Flight 會多帶元件名稱、props 與檔案路徑等除錯資訊。
// root 目錄要有 root.tsx，匯出 function Root({ url }: { url: URL })，回傳整個 <html>。
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { Readable } from "node:stream";
import { pathToFileURL } from "node:url";
import type { AddressInfo } from "node:net";
import react from "@vitejs/plugin-react";
import rsc from "@vitejs/plugin-rsc";
import { createBuilder } from "vite";
import { compose, LAB } from "./build.ts";

export type RscApp = {
  fetch: (r: Request) => Promise<Response>;
  /** 送到瀏覽器的檔案（相對路徑 → 內容），檢查「什麼沒有送出去」用。 */
  client: Map<string, string>;
  serve: () => Promise<{ url: string; close: () => Promise<void> }>;
  cleanup: () => void;
};

export async function buildRsc(root: string, overlays: string[] = [], mode: "production" | "development" = "production"): Promise<RscApp> {
  const { dir, cleanup } = compose(root, overlays);
  // React 在模組載入的那一刻依 NODE_ENV 選版本，SSR 那一半又是第一次請求才載入，所以設了就不還原。
  process.env.NODE_ENV = mode;
  let mod: { default: RscApp["fetch"] };
  try {
    fs.cpSync(path.join(LAB, "tools/rsc"), path.join(dir, "framework"), { recursive: true });
    const entry = (n: string) => path.join(dir, `framework/entry.${n}.tsx`);
    const builder = await createBuilder({
      root: dir, configFile: false, logLevel: "error", mode,
      plugins: [react(), rsc({ entries: { rsc: entry("rsc"), ssr: entry("ssr"), client: entry("browser") } })],
      environments: Object.fromEntries(["rsc", "ssr", "client"].map((n) => [n, { build: { outDir: path.join(dir, "dist", n) } }])),
    });
    await builder.buildApp();
    mod = (await import(pathToFileURL(path.join(dir, "dist/rsc/index.js")).href)) as typeof mod;
  } catch (e) { cleanup(); throw e; }
  const clientDir = path.join(dir, "dist/client"), client = new Map<string, string>();
  for (const f of fs.readdirSync(clientDir, { recursive: true, encoding: "utf8" })) if (/\.(js|css)$/.test(f)) client.set(f, fs.readFileSync(path.join(clientDir, f), "utf8"));
  if (!client.size) { cleanup(); throw new Error("沒有產生任何瀏覽器端檔案"); }
  const serve = async () => {
    const server = http.createServer(async (req, res) => {
      const url = new URL(req.url ?? "/", "http://localhost"), file = url.pathname.slice(1);
      const asset = client.get(file);
      if (asset !== undefined) { res.writeHead(200, { "content-type": file.endsWith(".css") ? "text/css" : "text/javascript" }); return void res.end(asset); }
      if (/\.\w+$/.test(file) && !file.endsWith("_.rsc")) { res.writeHead(404); return void res.end(); }
      const headers = new Headers(Object.entries(req.headers).filter((e): e is [string, string] => typeof e[1] === "string"));
      const init: RequestInit = { method: req.method ?? "GET", headers };
      if (req.method === "POST") Object.assign(init, { body: Readable.toWeb(req), duplex: "half" });
      try {
        const r = await mod.default(new Request(`http://${req.headers.host}${req.url}`, init));
        res.writeHead(r.status, Object.fromEntries(r.headers));
        if (r.body) for await (const chunk of r.body as unknown as AsyncIterable<Uint8Array>) res.write(chunk);
        res.end();
      } catch (e) { console.error("[server]", e instanceof Error ? e.message : e); if (!res.headersSent) res.writeHead(500); res.end(); }
    });
    await new Promise<void>((ok) => server.listen(0, "127.0.0.1", ok));
    return { url: `http://127.0.0.1:${(server.address() as AddressInfo).port}`, close: () => new Promise<void>((r) => { server.close(() => r()); server.closeAllConnections(); }) };
  };
  return { fetch: mod.default, client, serve, cleanup };
}
