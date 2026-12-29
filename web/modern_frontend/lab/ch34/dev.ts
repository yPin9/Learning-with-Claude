// 開發伺服器：瀏覽器要了幾個檔、改不同的檔案時 state 留不留得住。
import fs from "node:fs";
import http from "node:http";
import type { AddressInfo } from "node:net";
import path from "node:path";
import react from "@vitejs/plugin-react";
import { createServer, type InlineConfig } from "vite";
import { start } from "../server/api.ts";
import { buildApp, compose } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { withBrowser } from "../tools/stage.ts";

type Dev = { url: string; src: (file: string) => string; close: () => Promise<void> };
/** 在暫存目錄開一個 Vite 開發伺服器，port 由系統挑。 */
async function dev(root: string, config: InlineConfig = {}): Promise<Dev> {
  const { dir, cleanup } = compose(root), server = http.createServer();
  const vite = await createServer({
    root: path.join(dir, "app"), configFile: false, cacheDir: path.join(dir, ".vite"), plugins: [react()],
    logLevel: "silent",
    optimizeDeps: { include: ["react", "react-dom/client", "react/jsx-dev-runtime"] }, // 先備好，免得第一次打開時重新整理
    ...config, server: { middlewareMode: true, hmr: { server }, fs: { allow: [dir, fs.realpathSync(path.join(dir, "node_modules"))] }, ...config.server },
  });
  server.on("request", vite.middlewares);
  await new Promise<void>((r) => server.listen(0, "127.0.0.1", r));
  return {
    url: `http://127.0.0.1:${(server.address() as AddressInfo).port}`, src: (f) => path.join(dir, "app/src", f),
    close: async () => { await vite.close(); server.closeAllConnections(); await new Promise((r) => server.close(r)); cleanup(); },
  };
}

/** 等到主控台說更新完成或重新連線，再多等一下讓 React 畫完。 */
async function expectChange(consoles: string[]): Promise<void> {
  const done = () => consoles.some((c) => c.includes("hot updated") || c.includes("connected"));
  for (let i = 0; i < 100 && !done(); i++) await new Promise((r) => setTimeout(r, 50));
  if (!done()) throw new Error("改了檔案，5 秒內沒有任何更新");
  await new Promise((r) => setTimeout(r, 300));
}

await withBrowser(async (browser) => {
  const api = await start();
  const app = await dev("app", { optimizeDeps: { include: ["react", "react-dom/client", "react/jsx-dev-runtime", "zod"] }, server: { proxy: { "/api": api.url } } });
  try {
    const page = await browser.newPage(), files: string[] = [];
    page.on("request", (r) => { if (["script", "stylesheet"].includes(r.resourceType())) files.push(new URL(r.url()).pathname); });
    await page.goto(app.url); await page.locator(".block").first().waitFor();
    const kind = (f: string) => (f.includes("/.vite/") ? "預先打包的套件" : /^\/@(vite|react)|node_modules/.test(f) ? "開發工具" : "自己的檔案");
    const count: Record<string, string[]> = {};
    for (const f of files) (count[kind(f)] ??= []).push(f);
    console.log(`排程板，開發時：${files.length} 個請求（${Object.entries(count).map(([k, v]) => `${k} ${v.length}`).join("、")}）`);
    if (process.argv.includes("--show")) console.log(files.join("\n"));
    check("開發時一個檔案一個請求", (count["自己的檔案"]?.length ?? 0) > 15);
  } finally { await app.close(); await api.close(); }

  let modules = 0;
  const built = await buildApp({ minify: false, plugins: [{ name: "count", generateBundle(_, bundle) { for (const c of Object.values(bundle)) if (c.type === "chunk") modules += c.moduleIds.length; } }] });
  const js = built.assets.filter((a) => a.name.endsWith(".js")), code = js.map((a) => fs.readFileSync(path.join(built.dir, a.name), "utf8")).join("");
  built.cleanup();
  const boxed = code.match(/ __commonJSMin\(\(/g)?.length ?? 0;
  console.log(`排程板，打包後：${js.length} 個 .js，由 ${modules} 個模組攤平而成，其中 ${boxed} 個仍包在函式裡`);
  check("CommonJS 模組攤不平", boxed > 0 && boxed < modules);
  if (process.argv.includes("--show")) console.log(code.match(/.*__commonJSMin\(.*/g)?.join("\n"));

  const hot = await dev("ch34/hot");
  try {
    const page = await browser.newPage(), files: string[] = [], consoles: string[] = [];
    page.on("request", (r) => { if (r.resourceType() === "script" || r.resourceType() === "document") files.push(path.basename(new URL(r.url()).pathname) || "/"); });
    page.on("console", (m) => consoles.push(m.text()));
    if (process.argv.includes("--show")) console.log(await (await page.request.get(`${hot.url}/src/Search.tsx`)).text());
    const edits: { what: string; file: string; from: string; to: string }[] = [
      { what: "改元件的文字", file: "Search.tsx", from: "找會議室", to: "搜尋會議室" },
      { what: "元件多用一個 hook", file: "Search.tsx", from: "useEffect(()", to: "useState(0); useEffect(()" },
      { what: "改被匯入的常數", file: "hours.ts", from: "08:00", to: "09:00" },
      { what: "元件和函式混放", file: "Note.tsx", from: "備註 <", to: "附註 <" },
      { what: "最上層的元件檔多匯出一個常數", file: "App.tsx", from: "export function App", to: "export const TITLE = 1;\nexport function App" },
      { what: "沒有 React 的模組", file: "ticker.ts", from: "開著", to: "已經開" },
      { what: "入口檔", file: "main.tsx", from: "createRoot(", to: "/* 改過 */ createRoot(" },
    ];
    const got: Record<string, string> = {};
    for (const { what, file, from, to } of edits) {
      await page.goto(hot.url);
      await page.locator("#search").fill("Tai");
      await page.locator("#note").fill("投影");
      if (file === "ticker.ts") await page.getByText("開著 1 秒").waitFor();
      await page.evaluate(() => { document.body.dataset.boot = "same"; });
      files.length = 0; consoles.length = 0;
      const before = fs.readFileSync(hot.src(file), "utf8");
      if (!before.includes(from)) throw new Error(`${file} 裡沒有「${from}」`);
      fs.writeFileSync(hot.src(file), before.replace(from, to));
      await expectChange(consoles);
      if (file === "ticker.ts") await page.getByText("已經開 2 秒").waitFor();
      const r = await page.evaluate(() => ({ kept: document.body.dataset.boot === "same", search: document.querySelector<HTMLInputElement>("#search")!.value, note: document.querySelector<HTMLInputElement>("#note")!.value, tick: document.querySelector("#ticker")!.textContent }));
      const text = r.kept ? `重新要了 ${files.join("、")}；搜尋「${r.search}」、備註「${r.note}」` : "整頁重新載入，state 全部歸零";
      got[file + what] = text;
      console.log(`${what}（${file}）\n  ${text}${r.kept && consoles.some((c) => c.startsWith("effect")) ? "；effect 重跑了" : ""}${file === "ticker.ts" ? `；計時接著走：「${r.tick}」` : ""}`);
      const why = consoles.find((c) => c.includes("invalidate"));
      if (why) console.log(`  ${why.replace(/\. Learn more.*/, "")}`);
      fs.writeFileSync(hot.src(file), before); // 還原，下一輪從同一個起點開始
      await page.waitForTimeout(150);
    }
    const all = Object.values(got);
    check("改文字、改常數都留住 state", [0, 2, 3, 5].every((i) => all[i]!.endsWith("搜尋「Tai」、備註「投影」")));
    check("hook 變了，只有那個元件歸零", all[1]!.endsWith("搜尋「」、備註「投影」"));
    check("往上找不到人接，就整頁重新載入", [4, 6].every((i) => all[i]!.startsWith("整頁")));
  } finally { await hot.close(); }
});
finish();
