// 外掛實驗：鉤子何時被叫到、版本號放哪裡才不會打壞快取、transform 有沒有真的作用。
import fs from "node:fs";
import { SourceMap } from "node:module";
import path from "node:path";
import { createServer, type Plugin } from "vite";
import { buildApp, compose, kb, type Built } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { buildInfo, dropProbe, stampHtml } from "./plugins.ts";

process.setMaxListeners(30); // 這支腳本打包很多次，每次都登記一個離開時的清理
const short = (id: string) => path.basename(id.replace("\0", ""));
/** 只記錄、不改動。 */
function trace(log: string[]): Plugin {
  return {
    name: "trace", enforce: "pre",
    resolveId(source, importer) { if (importer && !source.includes("polyfill")) log.push(`resolveId ${source}`); return null; },
    load(id) { if (!id.endsWith(".html")) log.push(`load ${short(id)}`); return null; },
    transform(_, id) { if (!id.endsWith(".html")) log.push(`transform ${short(id)}（${this.environment.name}）`); return null; },
    generateBundle(_, bundle) { log.push(`generateBundle ${Object.keys(bundle).length} 個檔`); },
  };
}

const log: string[] = [], opts = { root: "ch34/page", overlays: ["ch34/stamp"], react: false as const, config: { build: { modulePreload: { polyfill: false } } } };
const built = await buildApp({ ...opts, plugins: [trace(log), buildInfo("v1")] });
built.cleanup();
console.log("打包時，board.ts 經過的鉤子：");
for (const l of log.filter((x) => x.includes("board.ts") || x.startsWith("generate"))) console.log(`  ${l}`);
check("三個鉤子依序被叫到", ["resolveId", "load", "transform"].every((h, i, all) => i === 0 || log.findIndex((l) => l.startsWith(`${all[i - 1]}`) && l.includes("board.ts")) < log.findIndex((l) => l.startsWith(h) && l.includes("board.ts"))));

const { dir, cleanup } = compose("ch34/page", ["ch34/stamp"]), lazy: string[] = [];
const vite = await createServer({ root: path.join(dir, "app"), configFile: false, logLevel: "error", cacheDir: path.join(dir, ".vite"), server: { middlewareMode: true, ws: false }, plugins: [trace(lazy), buildInfo("v1")] });
try {
  const times = (file: string) => lazy.filter((l) => l.startsWith(`transform ${file}`));
  console.log(`\n開發伺服器啟動後，轉換過 ${times("").length} 個檔`);
  const idle = times("").length;
  await vite.environments.client.transformRequest("/src/board.ts");
  console.log(`瀏覽器要了 board.ts：${times("").join("、")}`);
  await vite.environments.ssr!.transformRequest("/src/board.ts");
  console.log(`伺服器端也要同一個檔：${times("board.ts").join("、")}`);
  check("開發時等到有人要才轉換，每個環境各轉一次", idle === 0 && times("board.ts").length === 2);
} finally { await vite.close(); cleanup(); }

const script = (b: Built) => b.assets.find((a) => a.name.endsWith(".js"))!.name;
const name = async (plugins: Plugin[], overlays: string[]) => { const b = await buildApp({ ...opts, overlays, plugins }); b.cleanup(); return script(b); };
const inside = [await name([buildInfo("v1")], ["ch34/stamp"]), await name([buildInfo("v2")], ["ch34/stamp"])];
const outside = [await name([stampHtml("v1")], []), await name([stampHtml("v2")], [])];
console.log(`\n版本寫進程式：v1 ${inside[0]}，v2 ${inside[1]}\n版本寫進 HTML：v1 ${outside[0]}，v2 ${outside[1]}`);
check("版本放 HTML，程式檔名不變", inside[0] !== inside[1] && outside[0] === outside[1]);

/** 在 rooms.ts 最前面加一段註解。none：多一行，什麼都沒附；null：塞在同一行，並宣告行號沒動。 */
const banner = (map: "none" | "null"): Plugin => ({ name: "banner", enforce: "pre", transform: { filter: { id: /rooms\.ts$/ }, handler: (code) => (map === "none" ? `/* 內部使用 */\n${code}` : { code: `/* 內部使用 */ ${code}`, map: null }) } });
const lineOf = async (plugins: Plugin[]) => {
  const warned: string[] = [], keep = (m: string) => { warned.push(m); };
  const customLogger = { info() {}, warn: keep, warnOnce: keep, error: keep, clearScreen() {}, hasErrorLogged: () => false, hasWarned: false };
  const b = await buildApp({ root: "ch34/page", react: false, minify: false, plugins, config: { logLevel: "warn", customLogger, build: { sourcemap: true } } });
  try {
    const file = path.join(b.dir, script(b)), before = fs.readFileSync(file, "utf8").split("throw new Error")[0]!.split("\n");
    const hit = new SourceMap(JSON.parse(fs.readFileSync(`${file}.map`, "utf8"))).findEntry(before.length - 1, before.at(-1)!.length);
    return { line: "originalLine" in hit ? hit.originalLine + 1 : 0, warned };
  } finally { b.cleanup(); }
};
const right = await lineOf([]), broken = await lineOf([banner("none")]), kept = await lineOf([banner("null")]);
console.log(`\n外掛動了 rooms.ts，錯誤翻回第幾行？不動 ${right.line}、多塞一行又沒附對照 ${broken.line}、塞在同一行 ${kept.line}`);
console.log(`打包時的警告：${broken.warned.join("").match(/\[SOURCEMAP_BROKEN\][^:]*/)?.[0] ?? "沒有"}`);
check("沒附對照就會指錯行，而且有警告", right.line === kept.line && broken.line !== right.line && broken.warned.length === 1 && kept.warned.length === 0);

const js = (b: Built) => b.assets.filter((a) => a.name.endsWith(".js")).map((a) => fs.readFileSync(path.join(b.dir, a.name), "utf8")).join("");
const v1 = await buildApp(), clean = await buildApp({ plugins: [dropProbe()] });
try {
  const left = (b: Built) => js(b).includes("__probe"), size = (b: Built) => b.assets.filter((a) => a.name.endsWith(".js")).reduce((n, a) => n + a.bytes, 0);
  console.log(`\n排程板的量測碼：原本${left(v1) ? "有" : "沒有"}，加外掛後${left(clean) ? "還有" : "沒有了"}（少 ${size(v1) - size(clean)} bytes，整包 ${kb(size(v1))}）`);
  check("transform 拿掉了 probe", left(v1) && !left(clean));
} finally { v1.cleanup(); clean.cleanup(); }
finish();
