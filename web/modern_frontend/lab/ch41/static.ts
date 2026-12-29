// 靜態檔案沒有人能替每次回應產生 nonce，改用「內容的雜湊」指名哪些檔案可以執行。
import { createHash } from "node:crypto";
import type { Plugin } from "vite";

const sha = (text: string) => `sha256-${createHash("sha256").update(text).digest("base64")}`;

/** list 是 "entry" 時只列 HTML 裡的入口檔，用來示範它為什麼不夠：import() 載入的檔案會被擋。 */
export function hashed(list: "every" | "entry" = "every"): { plugin: Plugin; csp: () => string } {
  const hashes: string[] = [];
  return {
    plugin: {
      name: "hashed-csp",
      generateBundle: {
        order: "post", // 等 index.html 也產生好
        handler(_, bundle) {
          const html = bundle["index.html"];
          if (html?.type !== "asset" || typeof html.source !== "string") throw new Error("找不到 index.html");
          const integrity = Object.fromEntries(Object.values(bundle).flatMap((f) => (f.type === "chunk" ? [[`/${f.fileName}`, sha(f.code)] as const] : [])));
          html.source = html.source.replace(/<script type="module" crossorigin src="([^"]+)"/g, (tag, src: string) => {
            const hash = integrity[src];
            if (!hash) throw new Error(`HTML 裡的 ${src} 不在打包結果裡`);
            if (list === "entry") hashes.push(hash);
            return `${tag} integrity="${hash}"`;
          });
          if (list === "entry") return;
          // import() 沒有地方寫 integrity，用 import map 告訴瀏覽器哪個網址對哪個指紋。它自己也是行內腳本，也要列名單
          const map = JSON.stringify({ integrity });
          html.source = html.source.replace("<script", () => `<script type="importmap">${map}</script>\n    <script`);
          hashes.push(sha(map), ...Object.values(integrity));
        },
      },
    },
    csp() {
      if (!hashes.length) throw new Error("沒有算到任何雜湊，政策會是空的");
      return `script-src ${hashes.map((h) => `'${h}'`).join(" ")} 'strict-dynamic'; object-src 'none'; base-uri 'none'; require-trusted-types-for 'script'`;
    },
  };
}
