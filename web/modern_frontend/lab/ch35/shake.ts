// 沒有用到的程式，什麼寫法刪得掉、什麼寫法刪不掉。每一格都真的打包一次，看字串 SPARE 還在不在。
import { gzipSync } from "node:zlib";
import { check, finish } from "../tools/check.ts";
import { bundle, type Files } from "./bundle.ts";

const LIB = `export const used = () => "USED";\nexport const spare = () => "SPARE";`;
const NAMED = `import { used } from "./lib.js"; console.log(used());`;
const withSpare = (spare: string) => ({ "main.js": NAMED, "lib.js": `export const used = () => "USED";\n${spare}` });
type Case = [name: string, gone: boolean, files: Files, pure?: string[]];
const GROUPS: Record<string, Case[]> = {
  "怎麼匯入": [
    ["import { used }", true, { "main.js": NAMED, "lib.js": LIB }],
    ["import * as lib，用 lib.used()", true, { "main.js": `import * as lib from "./lib.js"; console.log(lib.used());`, "lib.js": LIB }],
    ["import * as lib，用 lib[名字]()", false, { "main.js": `import * as lib from "./lib.js"; console.log(lib[location.hash]());`, "lib.js": LIB }],
    ["import * as lib，把 lib 整個傳出去", false, { "main.js": `import * as lib from "./lib.js"; console.log(lib);`, "lib.js": LIB }],
  ],
  "怎麼匯出": [
    ["export default { used, spare }", false, { "main.js": `import lib from "./lib.js"; console.log(lib.used());`, "lib.js": `export default { used: () => "USED", spare: () => "SPARE" };` }],
    ["一個 class，兩個方法", false, { "main.js": `import { Lib } from "./lib.js"; console.log(new Lib().used());`, "lib.js": `export class Lib { used() { return "USED"; } spare() { return "SPARE"; } }` }],
    ["CommonJS：exports.spare = …", true, { "main.js": NAMED.replace(".js", ".cjs"), "lib.cjs": `exports.used = () => "USED"; exports.spare = () => "SPARE";` }],
    ["CommonJS：module.exports = { … }", false, { "main.js": NAMED.replace(".js", ".cjs"), "lib.cjs": `module.exports = { used: () => "USED", spare: () => "SPARE" };` }],
  ],
  "載入時有沒有執行東西": [
    ["spare = new Map([[\"SPARE\", 1]])", true, withSpare(`export const spare = new Map([["SPARE", 1]]);`)],
    ["spare = register(\"SPARE\")，會改全域", false, withSpare(`function register(x) { window.last = x; return x; }\nexport const spare = register("SPARE");`)],
    ["同上，前面加 /* @__PURE__ */", true, withSpare(`function register(x) { window.last = x; return x; }\nexport const spare = /* @__PURE__ */ register("SPARE");`)],
  ],
  "桶狀檔案 index.js 轉手匯出 a.js 和 b.js": [
    ["b.js 只有函式", true, { "main.js": NAMED.replace("lib", "index"), "index.js": `export * from "./a.js"; export * from "./b.js";`, "a.js": `export const used = () => "USED";`, "b.js": `export const spare = () => "SPARE";` }],
    ["b.js 載入時改了全域", false, { "main.js": NAMED.replace("lib", "index"), "index.js": `export * from "./a.js"; export * from "./b.js";`, "a.js": `export const used = () => "USED";`, "b.js": `window.x = "SPARE"; export const spare = 1;` }],
    ["同上，套件標了 sideEffects: false", true, { "main.js": NAMED.replace("lib", "index"), "index.js": `export * from "./a.js"; export * from "./b.js";`, "a.js": `export const used = () => "USED";`, "b.js": `window.x = "SPARE"; export const spare = 1;` }, ["index.js", "b.js"]],
  ],
};
let wrong = 0;
for (const [title, cases] of Object.entries(GROUPS)) {
  console.log(title);
  for (const [name, gone, files, pure] of cases) {
    const { code } = await bundle(files, pure ? { pure } : {});
    if (!code.includes("USED")) throw new Error(`${name}：連用到的都不見了，實驗無效`);
    const kept = code.includes("SPARE");
    if (kept === gone) wrong++;
    console.log(`  ${kept ? "留下" : "刪掉"}  ${name}`);
  }
}
check("十四種寫法都和預期相同", wrong === 0);

const setup = await bundle({ "main.js": `import "./setup.js"; console.log("USED");`, "setup.js": `window.locale = "zh-Hant-TW";` }, { pure: ["setup.js"] });
console.log(`\n標錯 sideEffects: false，import "./setup.js" 還在嗎：${setup.code.includes("locale") ? "還在" : "整個檔案不見了"}，警告 ${setup.warnings.length} 個`);
check("標錯的代價是少執行一段程式，而且沒有警告", !setup.code.includes("locale") && setup.warnings.length === 0);

const use = `const Input = z.array(z.object({ room: z.string() })); console.log(Input.parse(window.data));`;
console.log("\nzod，同一段檢查，gzip：");
const size: Record<string, number> = {};
for (const [name, code] of [['import * as z from "zod"', `import * as z from "zod"; ${use}`], ['import { z } from "zod"', `import { z } from "zod"; ${use}`], ['import { array, object, string } from "zod"', `import { array, object, string } from "zod"; ${use.replaceAll("z.", "")}`], ['import * as z from "zod/mini"', `import * as z from "zod/mini"; ${use}`]] as const) {
  size[name] = gzipSync((await bundle({ "main.js": code })).code).length;
  console.log(`  ${(size[name]! / 1000).toFixed(1).padStart(4)} kB  ${name}`);
}
const [star, z, named, mini] = Object.values(size) as [number, number, number, number];
check("換匯入寫法沒有差別，換套件的設計才有", star === z && z === named && mini < star / 3);

const page = { "main.js": `import { a } from "./index.js"; a(); button.onclick = () => import("./report.js").then(({ used }) => used());`, "index.js": `export { a } from "./a.js"; export { used } from "./report.js";`, "a.js": `export const a = () => 1;`, "report.js": LIB };
const fine = await bundle(page), noisy = await bundle({ ...page, "report.js": `${LIB}\nwindow.reports = 1;` });
console.log(`\n首頁從桶狀檔案拿 a，報表用 import()：report.js 只有函式 ${fine.chunks.length} 個檔；載入時改了全域 ${noisy.chunks.length} 個檔`);
console.log(`  ${/\[INEFFECTIVE_DYNAMIC_IMPORT\]/.exec(noisy.warnings.join(""))?.[0] ?? "沒有警告"}`);
check("桶狀檔案會讓切割失效", fine.chunks.length === 2 && noisy.chunks.length === 1);
finish();
