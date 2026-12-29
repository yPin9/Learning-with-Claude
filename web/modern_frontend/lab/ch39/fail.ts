// 兩個小頁面，各自不用編譯器、用編譯器跑一次：memo 什麼時候擋不住；什麼時候擋過頭。
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import type { PluginOption } from "vite";
import { buildApp, LAB } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { compiler, compilerFor, countChildren } from "./compiler.ts";
import { inspect } from "./report.ts";

const runs: Record<string, Record<string, number>> = {}, shown: Record<string, string> = {};
for (const on of [false, true]) {
  const name = on ? "用編譯器" : "只用手寫的", built = await buildApp({ root: "ch39", plugins: [on ? compiler() : [], countChildren] });
  try {
    await stage({ built }, async ({ page, url }) => {
      await page.locator("li").first().waitFor();
      await page.evaluate(() => { globalThis.__ran = {}; });
      for (let i = 0; i < 10; i++) await page.locator("#again").click();
      runs[name] = await page.evaluate(() => globalThis.__ran!);
      await page.goto(`${url}/stale`);
      await page.locator("#filter").fill("tai");
      shown[name] = await page.locator("#rows").innerText();
    });
  } finally { built.cleanup(); }
}
const ids = ["數字與字串", "useCallback", "物件字面值", "箭頭函式", "children", "useMemo 依賴新物件", "讀 context"];
console.log("父元件重跑 10 次，包了 memo 的孩子各執行幾次（手寫／用編譯器）");
for (const id of ids) console.log(`  ${id}：${runs["只用手寫的"]![id] ?? 0}／${runs["用編譯器"]![id] ?? 0}`);
console.log(`在篩選框打 tai，畫面列出\n  不用編譯器：${shown["只用手寫的"]}\n  用編譯器　：${shown["用編譯器"]}`);
const stale = inspect(path.resolve(import.meta.dirname, "src/Stale.tsx"));
const lint = spawnSync("npx", ["oxlint", "-f", "json", "ch39/src/Stale.tsx"], { cwd: LAB, encoding: "utf8" });
const found = JSON.parse(lint.stdout) as { diagnostics: unknown[]; number_of_files: number }; // oxlint 自己的輸出，格式固定
if (!found.number_of_files) throw new Error("lint 一個檔案都沒查到");
console.log(`編譯器對它的紀錄：${stale.map((r) => `${r.name} ${r.state}`).join("、")}；lint 找到 ${found.diagnostics.length} 個問題`);

console.log("-- 只用在一部分程式上");
/** 不壓縮打包，數有幾個函式帶著編譯器的快取。 */
async function compiled(plugin: PluginOption): Promise<number> {
  const built = await buildApp({ minify: false, plugins: [plugin] });
  try {
    const code = built.assets.filter((a) => a.name.endsWith(".js")).map((a) => fs.readFileSync(path.join(built.dir, a.name), "utf8")).join("\n");
    return (code.match(/const \$ = [\w$.]*compiler_runtime\.c\(\d+\)/g) ?? []).length;
  } finally { built.cleanup(); }
}
const all = await compiled(compiler()), some = await compiled(compilerFor([/\/src\/(Board|Row|Slot)\.tsx$/])), marked = await compiled(compiler({ compilationMode: "annotation" })), none = await compiled([]);
console.log(`v1 帶著快取的函式：全部編譯 ${all} 個，只列 Board、Row、Slot 三個檔 ${some} 個，annotation 模式 ${marked} 個，不用 ${none} 個`);

const plain = runs["只用手寫的"]!, auto = runs["用編譯器"]!;
check("手寫的 memo：五種寫法完全沒擋到", ids.filter((id) => plain[id] === 10).length === 5);
check("編譯器：只剩讀 context 的那個", ids.filter((id) => auto[id]).join() === "讀 context");
check("自己改自己的物件：編譯後停在舊畫面，而且沒有任何警告", shown["只用手寫的"] === "Taipei" && shown["用編譯器"] !== "Taipei" && stale[0]?.state === "編譯" && found.diagnostics.length === 0);
check("可以只編譯名單上的檔案", all > some && some === 4 && marked === 0 && none === 0);
finish();
