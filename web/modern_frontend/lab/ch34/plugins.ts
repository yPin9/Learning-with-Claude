// 三個小外掛，各用到一種鉤子。
import type { Plugin } from "vite";

/** 虛擬模組：程式可以 import { version } from "virtual:build"，內容由外掛現場產生。 */
export function buildInfo(version: string): Plugin {
  const id = "virtual:build", inside = `\0${id}`; // \0 開頭是慣例，告訴其他外掛「這不是硬碟上的檔案」
  return {
    name: "build-info",
    resolveId: { filter: { id: /^virtual:build$/ }, handler: () => inside },
    load: { filter: { id: /^\0virtual:build$/ }, handler: () => `export const version = ${JSON.stringify(version)};` },
  };
}

/** 把版本寫進 HTML 的 <meta>，程式檔的內容不變。 */
export function stampHtml(version: string): Plugin {
  return { name: "stamp-html", transformIndexHtml: () => [{ tag: "meta", attrs: { name: "build", content: version }, injectTo: "head" }] };
}

/** 正式版拿掉量測用的 probe("…")。換成等長的空白，後面的位置都沒動，所以可以宣告 map: null。 */
export function dropProbe(): Plugin {
  return {
    name: "drop-probe",
    apply: "build",
    enforce: "pre", // 要在 JSX 被改寫之前看到原始碼
    transform: {
      filter: { id: /\.tsx$/, code: /probe\(/ },
      handler: (code) => ({ code: code.replace(/^ *probe\("\w+"\);$/gm, (s) => " ".repeat(s.length)), map: null }),
    },
  };
}
