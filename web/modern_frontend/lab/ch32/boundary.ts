// 三種常見的錯：瀏覽器元件匯入伺服器檔案、加上 server-only 之後、伺服器元件用 hook。
// 加 --dev 只跑最後一種，看開發版的錯誤訊息（React 在載入時選版本，要分兩個程序跑）。
import { stripVTControlCharacters } from "node:util";
import { buildRsc } from "../tools/rsc.ts";

const mode = process.argv.includes("--dev") ? "development" : "production";
const quiet = <T,>(fn: () => Promise<T>) => { const e = console.error; console.error = () => {}; return fn().finally(() => { console.error = e; }); };
const line = (s: string) => stripVTControlCharacters(s).replace(/\/\S*felab-\w+\//g, "").split("\n").map((l) => l.trim()).filter(Boolean);
async function attempt(name: string, overlays: string[]) {
  try {
    const app = await quiet(() => buildRsc("app", ["ch32/rsc", ...overlays], mode));
    const js = [...app.client.values()].join("\n");
    let ran = "";
    try { const r = await quiet(() => app.fetch(new Request("http://x/"))); await r.text(); } catch (e) { ran = `，打開頁面時：${line(e instanceof Error ? e.message : String(e))[0]}`; }
    console.log(`${name}：打包成功，瀏覽器的程式裡${js.includes("postgres://") ? "有" : "沒有"}資料庫連線字串${ran}`);
    app.cleanup();
    return js.includes("postgres://");
  } catch (e) {
    console.log(`${name}：打包失敗`);
    for (const l of line(e instanceof Error ? e.message : String(e)).slice(0, 4)) console.log(`  ${l}`);
    return null;
  }
}
if (mode === "development") { await attempt("Filter 忘了 use client，開發版", ["ch32/hook"]); process.exit(); }
const results = [
  await attempt("原本的寫法", []),
  await attempt("Fold 直接匯入 db.ts", ["ch32/leak"]),
  await attempt("同上，db.ts 加了 server-only", ["ch32/leak", "ch32/guard"]),
  await attempt("只加 server-only，沒有誤用", ["ch32/guard"]),
  await attempt("Filter 忘了 use client", ["ch32/hook"]),
];
if (String(results.slice(0, 4)) !== "false,true,,false") { console.log(results); throw new Error("結果和正文寫的不同"); }
