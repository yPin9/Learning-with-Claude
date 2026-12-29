// 改一行，回訪的人要重新下載多少。四種切法 × 三種改動；另外量壓縮方式與瀏覽器目標。
import fs from "node:fs";
import path from "node:path";
import { brotliCompressSync, constants, gzipSync, zstdCompressSync } from "node:zlib";
import react from "@vitejs/plugin-react";
import { build, type InlineConfig, type Plugin } from "vite";
import { buildApp, compose } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { everything, initial } from "./budget.ts";

const swap = (file: RegExp, from: string, to: string): Plugin => ({
  name: "swap", enforce: "pre",
  transform(code, id) { if (!file.test(id)) return null; if (!code.includes(from)) throw new Error(`${id} 裡沒有「${from}」`); return code.replace(from, to); },
});
const EDITS: [string, Plugin[]][] = [
  ["改標題列一個字", [swap(/\/Header\.tsx$/, "找會議室", "搜尋會議室")]],
  ["改報表一個字", [swap(/\/report\.ts$/, "會議室使用率", "使用率")]],
  ["升級 react-dom", [swap(/react-dom-client\.production\.js$/, '"19.3.1"', '"19.3.2"')]], // 只改版本字串，模擬換了一版
];
const group = { rolldownOptions: { output: { codeSplitting: { groups: [{ name: "react", test: /node_modules[\\/](react|react-dom|scheduler)[\\/]/ }] } } } };
const WAYS: [string, string[], InlineConfig["build"]][] = [
  ["v1，一個檔", [], {}],
  ["報表切出去", ["ch35/app"], {}],
  ["再把 React 分開", ["ch35/app"], group],
  ["再加 import map", ["ch35/app"], { ...group, chunkImportMap: true }],
];
type Out = { first: Map<string, number>; later: Map<string, number> };
const kb = (n: number) => (n / 1000).toFixed(1), sum = (m: Iterable<number>) => [...m].reduce((a, b) => a + b, 0);
/** 每次都在同一個目錄打包：import map 用的識別碼會隨專案路徑改變，換目錄就比不出來。 */
async function make(dir: string, config: InlineConfig["build"], plugins: Plugin[]): Promise<Out> {
  const out = path.join(dir, "dist"), before = process.env.NODE_ENV;
  process.env.NODE_ENV = "production";
  try { await build({ root: path.join(dir, "app"), configFile: false, logLevel: "error", plugins: [react(), ...plugins], build: { outDir: out, emptyOutDir: true, ...config } }); }
  finally { if (before === undefined) delete process.env.NODE_ENV; else process.env.NODE_ENV = before; }
  const first = new Map(initial(out).map((f) => [f.name, f.gzip]));
  return { first, later: new Map(everything(out).filter((f) => !first.has(f.name)).map((f) => [f.name, f.gzip])) };
}
const cost: Record<string, number[]> = {};
for (const [way, overlays, config] of WAYS) {
  const { dir, cleanup } = compose("app", overlays), base = await make(dir, config, []);
  console.log(`${way}：首頁 ${[...base.first.values()].map(kb).join("＋")} kB${base.later.size ? `，報表 ${kb(sum(base.later.values()))} kB` : ""}`);
  for (const [edit, plugins] of EDITS) {
    const now = await make(dir, config, plugins), fresh = (a: Map<string, number>, b: Map<string, number>) => sum([...a].filter(([n]) => !b.has(n)).map(([, g]) => g));
    const first = fresh(now.first, base.first), later = fresh(now.later, base.later);
    if (!first && !later) throw new Error(`${edit} 之後沒有任何檔案變動，實驗無效`);
    (cost[way] ??= []).push(first);
    console.log(`  ${edit}：首頁重新下載 ${kb(first)} kB${base.later.size ? `，報表${later ? "也要重新下載" : "不用"}` : ""}`);
  }
  cleanup();
}
const c = Object.values(cost);
check("分開之後，改自己的程式不必重下 React", c[2]![0]! < c[1]![0]! / 10);
check("改報表會連累首頁，import map 可以擋住", c[2]![1]! > 0 && c[3]![1] === 0);

const built = await buildApp({ overlays: ["ch35/app"] });
const main = fs.readFileSync(path.join(built.dir, built.assets.find((a) => a.name.endsWith(".js"))!.name));
built.cleanup();
console.log(`\n首頁那個檔，原始 ${kb(main.length)} kB`);
const br = (q: number) => brotliCompressSync(main, { params: { [constants.BROTLI_PARAM_QUALITY]: q } }).length;
for (const [name, n] of [["gzip（預設等級 6）", gzipSync(main).length], ["brotli 等級 4，邊送邊壓", br(4)], ["brotli 等級 11，建置時壓好", br(11)], ["zstd 等級 19", zstdCompressSync(main, { params: { [constants.ZSTD_c_compressionLevel]: 19 } }).length]] as const) console.log(`  ${name}：${kb(n)} kB`);

console.log("\n瀏覽器目標（v1，gzip）：");
const sizes: number[] = [];
for (const [name, target] of [["esnext", "esnext"], ["預設（baseline-widely-available）", undefined], ["es2015", "es2015"]] as const) {
  const b = await buildApp(target ? { config: { build: { target } } } : {});
  b.cleanup();
  sizes.push(sum(b.assets.filter((a) => a.name.endsWith(".js")).map((a) => a.gzip)));
  console.log(`  ${name}：${kb(sizes.at(-1)!)} kB`);
}
check("目標越舊，檔案越大", sizes[0]! <= sizes[1]! && sizes[1]! < sizes[2]!);
finish();
