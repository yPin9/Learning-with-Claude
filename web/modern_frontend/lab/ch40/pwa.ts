// 打包外掛：把 worker/sw.ts 變成 /sw.js，並把「這一版有哪些檔案」寫在最前面。Workbox 的 precache 做的是同一件事，加上更多情況的處理。
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { stripTypeScriptTypes } from "node:module";
import type { Plugin } from "vite";

process.removeAllListeners("warning"); // stripTypeScriptTypes 仍標示為實驗性，每次都會印警告

export const worker = (name: "sw" | "off", header = ""): string =>
  header + stripTypeScriptTypes(fs.readFileSync(path.join(import.meta.dirname, "worker", `${name}.ts`), "utf8")).replace(/^export \{\};.*\n/m, ""); // service worker 用一般腳本註冊，不能有 export

export function pwa(): Plugin {
  return {
    name: "pwa",
    transformIndexHtml: () => [
      { tag: "link", attrs: { rel: "manifest", href: "/manifest.webmanifest" }, injectTo: "head" },
      { tag: "meta", attrs: { name: "theme-color", content: "#1f5fbf" }, injectTo: "head" },
    ],
    generateBundle: {
      order: "post", // 等其他外掛都產生完，清單才完整
      handler(_, bundle) {
        const files = Object.values(bundle).filter((f) => !f.fileName.endsWith(".map"));
        if (!files.length) throw new Error("沒有任何檔案可以列進 service worker");
        const hash = createHash("sha256");
        for (const f of files) hash.update(f.fileName).update(f.type === "chunk" ? f.code : f.source);
        const list = files.map((f) => (f.fileName === "index.html" ? "/" : `/${f.fileName}`));
        const version = hash.digest("hex").slice(0, 8); // 內容一樣，版本就一樣，瀏覽器不會以為有新版
        this.emitFile({ type: "asset", fileName: "sw.js", source: worker("sw", `const VERSION = ${JSON.stringify(version)}, FILES = ${JSON.stringify(list)};\n`) });
      },
    },
  };
}
