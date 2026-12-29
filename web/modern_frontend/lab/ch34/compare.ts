// 同一個六檔案的頁面，五種送法：請求幾波、多大、行為是否相同、出錯時對不對得回原始檔。
import fs from "node:fs";
import { SourceMap } from "node:module";
import os from "node:os";
import path from "node:path";
import { gzipSync } from "node:zlib";
import type { Browser } from "@playwright/test";
import { serve } from "../practice-a/serve.ts";
import { start } from "../server/api.ts";
import { buildApp, LAB } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { withBrowser } from "../tools/stage.ts";
import { hoist, wrap, type Output } from "./mini/emit.ts";
import { graph } from "./mini/graph.ts";

const PAGE = path.join(LAB, "ch34/page"), order = graph(path.join(PAGE, "src"), "main.ts");
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "felab-34-"));
process.once("exit", () => fs.rmSync(tmp, { recursive: true, force: true }));
const slow = async (req: { url?: string | undefined }) => { if (/\.(js|ts)$/.test(req.url ?? "")) await new Promise((r) => setTimeout(r, 100)); return false; };

/** 把迷你打包器的輸出擺成一個可以開的網站。 */
function site(name: string, out: Output): string {
  const dir = path.join(tmp, name);
  fs.mkdirSync(dir);
  fs.writeFileSync(path.join(dir, "bundle.js"), out.code);
  fs.writeFileSync(path.join(dir, "bundle.js.map"), out.map);
  fs.writeFileSync(path.join(dir, "index.html"), fs.readFileSync(path.join(PAGE, "index.html"), "utf8").replace("./src/main.ts", "./bundle.js"));
  return dir;
}

type Seen = { files: string[]; waves: number; bytes: number; gzip: number; story: string; error: string; at: { file: string; line: number; col: number } };
async function visit(browser: Browser, url: string): Promise<Seen> {
  const page = await browser.newPage(), errors: Error[] = [];
  page.setDefaultTimeout(8000);
  page.on("pageerror", (e) => errors.push(e));
  await page.goto(url, { waitUntil: "load" });
  await page.locator("#list li").first().waitFor();
  const reqs = await page.evaluate(() => (performance.getEntriesByType("resource") as PerformanceResourceTiming[])
    .filter((r) => /\.(js|ts)$/.test(r.name)).map((r) => ({ name: r.name, start: r.startTime, end: r.responseEnd })).sort((a, b) => a.start - b.start));
  if (!reqs.length) throw new Error("沒有錄到任何程式檔的請求，量測無效");
  let waves = 0, end = -1;
  for (const r of reqs) if (r.start >= end) { waves++; end = r.end; }
  const bodies = await Promise.all(reqs.map(async (r) => (await page.request.get(r.name)).body()));
  const read = async () => `${await page.locator("#count").innerText()}｜${(await page.locator("#list li").allInnerTexts()).join("、")}`;
  const story = [await read()];
  await page.getByRole("button", { name: "Tokyo" }).click();
  await page.getByRole("button", { name: "Seoul" }).click();
  story.push(await read());
  await page.locator("#osaka").click();
  const [, file, line, col] = /\(?https?:\/\/[^/]+\/(\S+?):(\d+):(\d+)/.exec(errors[0]?.stack ?? "") ?? [];
  if (!file) throw new Error("按了「查 Osaka」卻沒有收到錯誤");
  await page.close();
  return { files: reqs.map((r) => path.basename(r.name)), waves, bytes: bodies.reduce((n, b) => n + b.length, 0), gzip: bodies.reduce((n, b) => n + gzipSync(b).length, 0), story: story.join(" → "), error: errors[0]!.message, at: { file, line: Number(line), col: Number(col) } };
}
/** 用 source map 把「輸出檔的第幾行第幾欄」翻回原始檔。 */
function back(mapFile: string, at: Seen["at"]): string {
  const hit = new SourceMap(JSON.parse(fs.readFileSync(mapFile, "utf8"))).findEntry(at.line - 1, at.col - 1);
  return "originalSource" in hit ? `${path.basename(hit.originalSource)} 第 ${hit.originalLine + 1} 行` : "對不到";
}

const options = { root: "ch34/page", react: false as const, config: { build: { sourcemap: true, modulePreload: { polyfill: false }, rolldownOptions: { experimental: { attachDebugInfo: "none" as const } } } } }; // 關掉模組路徑的註解，大小才不會隨暫存目錄變
const plain = await buildApp({ ...options, minify: false }), small = await buildApp(options);
const dirs: [string, string][] = [["包函式", site("wrap", wrap(order))], ["攤平", site("hoist", hoist(order))], ["Rolldown，不壓縮", plain.dir], ["Rolldown，壓縮", small.dir]];
try {
  await withBrowser(async (browser) => {
    const raw = await serve(PAGE, { handler: slow });
    const seen: [string, Seen][] = [];
    try { seen.push(["不打包", await visit(browser, raw.page)]); } finally { await raw.close(); }
    for (const [name, dir] of dirs) {
      const s = await start({ publicDir: dir, handler: slow });
      try { seen.push([name, await visit(browser, s.url)]); } finally { await s.close(); }
    }
    for (const [name, r] of seen) console.log(`${name}：${r.files.length} 個檔、${r.waves} 波，${r.bytes} bytes，gzip ${r.gzip}`);
    const first = seen[0]![1];
    console.log(`\n畫面：${first.story}`);
    check("五種送法的行為相同", seen.every(([, r]) => r.story === first.story && r.error === first.error), first.error);
    console.log("\n按「查 Osaka」，錯誤發生在：");
    console.log(`  不打包：${path.basename(first.at.file)} 第 ${first.at.line} 行`);
    const homes = dirs.map(([name, dir], i) => {
      const { at } = seen[i + 1]![1], home = back(path.join(dir, `${at.file}.map`), at);
      console.log(`  ${name}：${path.basename(at.file).replace(/-[\w-]{8}\./, "-….")} 第 ${at.line} 行第 ${at.col} 欄 → ${home}`);
      return home;
    });
    check("source map 都翻回同一行", homes.every((h) => h === `rooms.ts 第 ${first.at.line} 行`));
  });
  const js = (b: typeof plain) => fs.readFileSync(path.join(b.dir, b.assets.find((a) => a.name.endsWith(".js"))!.name), "utf8");
  const has = (code: string) => (code.includes("getUTCDay") ? "還在" : "不見了");
  console.log(`\n沒有人用的 weekday()：攤平版${has(hoist(order).code)}，Rolldown 版${has(js(plain))}`);
  check("Rolldown 刪掉沒人用的函式，迷你版沒有", hoist(order).code.includes("getUTCDay") && !js(plain).includes("getUTCDay"));
  if (process.argv.includes("--show")) console.log(`\n${js(plain)}\n----\n${js(small)}`);
} finally { plain.cleanup(); small.cleanup(); }
finish();
