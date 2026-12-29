// 打包後的檔案裡有什麼是你沒打算公開的：環境變數與 source map。
import fs from "node:fs";
import path from "node:path";
import type { Plugin } from "vite";
import { start } from "../server/api.ts";
import { buildApp } from "../tools/build.ts";

process.env.VITE_REPORT_KEY = "vite-key-123";
process.env.REPORT_KEY = "plain-key-456";
const use: Plugin = { name: "use-env", enforce: "pre", transform: (code, id) => (id.endsWith("src/main.tsx") ? `${code}\nconsole.debug(import.meta.env.VITE_REPORT_KEY, import.meta.env.REPORT_KEY);` : undefined) };
const COMMENT = "它用 zod 檢查輸入"; // report.ts 裡的一句中文註解，用來認出原始碼
for (const sourcemap of [false, true, "hidden"] as const) {
  const built = await buildApp({ plugins: [use], config: { build: { sourcemap } } }), server = await start({ publicDir: built.dir });
  try {
    const js = built.assets.find((a) => a.name.endsWith(".js"))!.name, code = fs.readFileSync(path.join(built.dir, js), "utf8");
    if (!sourcemap) console.log(`打包結果裡找得到 VITE_REPORT_KEY 的值：${code.includes("vite-key-123") ? "是" : "否"}；REPORT_KEY 的值：${code.includes("plain-key-456") ? "是" : "否"}`);
    const map = await fetch(`${server.url}/${js}.map`), text = map.ok ? await map.text() : "";
    console.log(`sourcemap: ${JSON.stringify(sourcemap)}｜檔尾註明位置：${code.includes("sourceMappingURL") ? "有" : "沒有"}｜直接要 .js.map：${map.status}${text.includes(COMMENT) ? "，拿到含註解的原始碼" : ""}`);
  } finally { await server.close(); built.cleanup(); }
}
