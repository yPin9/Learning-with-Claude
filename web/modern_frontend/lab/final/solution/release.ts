// 要上線的那一份怎麼做出來。關卡測的就是這個函式的產物，不是開發伺服器。
import { createHash } from "node:crypto";
import type { Plugin } from "vite";
import { stampHtml } from "../../ch34/plugins.ts";
import { takeMaps } from "../../ch42/receive.ts";
import { buildApp } from "../../tools/build.ts";
import type { MakeRelease } from "../contract.ts";

const VERSION = "2026-12-29.1"; // 真的專案用 git 的提交編號
const sha = (text: string) => `sha256-${createHash("sha256").update(text).digest("base64")}`;

/** 和 Ch 41 的 hashed() 同一個做法：用雜湊時 import() 拿不到入口檔的信任，所以每個檔案都要列，再用 import map 告訴瀏覽器指紋。 */
function listed(): { plugin: Plugin; sources: string[] } {
  const sources: string[] = [];
  return { sources, plugin: { name: "listed-csp", generateBundle: { order: "post", handler(_, bundle) {
    const html = bundle["index.html"];
    if (html?.type !== "asset" || typeof html.source !== "string") throw new Error("找不到 index.html");
    const integrity = Object.fromEntries(Object.values(bundle).flatMap((f) => (f.type === "chunk" ? [[`/${f.fileName}`, sha(f.code)] as const] : [])));
    const map = JSON.stringify({ integrity });
    sources.push(sha(map), ...Object.values(integrity));
    html.source = html.source
      .replace(/<script type="module" crossorigin src="([^"]+)"/g, (tag, src: string) => `${tag} integrity="${integrity[src]}"`)
      .replace("<script", () => `<script type="importmap">${map}</script>\n    <script`); // 要排在第一個模組之前
  } } } };
}

export const release: MakeRelease = async ({ root, plugins = [] }) => {
  const list = listed();
  const built = await buildApp({ root, plugins: [...plugins, stampHtml(VERSION), list.plugin], config: { build: { sourcemap: "hidden" } } });
  const policy = [`script-src ${list.sources.map((s) => `'${s}'`).join(" ")}`, "object-src 'none'", "base-uri 'none'", "require-trusted-types-for 'script'",
    "connect-src 'self'", "form-action 'self'", "frame-ancestors 'none'", "report-uri /api/telemetry"].join("; ");
  return { dir: built.dir, version: VERSION, maps: takeMaps(built.dir), cleanup: built.cleanup, csp: () => policy };
};
