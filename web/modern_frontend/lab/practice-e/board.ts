// 把起點和你的修改拼成一份完整的 app。
import fs from "node:fs";
import path from "node:path";
import { buildApp, LAB, type Built } from "../tools/build.ts";
import { typecheck } from "../tools/typecheck.ts";

/** 起點：參考修正，加上 Ch 21 的表單、Ch 27 的日期，最後是這個練習給的畫面。 */
export const BASE = ["app", "answers/fixed", "ch21/app", "ch27/app", "practice-e/starter"];
/** 換成 data.ts 之後沒有人用的舊檔。留著會讓人以為它們還有作用。 */
const UNUSED = ["src/useBookings.ts", "src/useLive.ts"];

/** 依序疊好，寫成 dir/app 與 dir/shared。 */
export function assemble(dir: string, layers: string[]): void {
  for (const l of layers) fs.cpSync(path.join(LAB, l), path.join(dir, "app"), { recursive: true });
  for (const f of UNUSED) fs.rmSync(path.join(dir, "app", f), { force: true });
  fs.cpSync(path.join(LAB, "shared"), path.join(dir, "shared"), { recursive: true });
}

/** 收目錄，回傳可以打包的根目錄。完整的 app 直接用；只有 src/ 的（solution、alt）先疊在起點上。 */
export function rootOf(given: string | undefined, extra: string[] = []): { root: string; cleanup: () => void } {
  const dir = path.resolve(given ?? "practice-e/my-board"), rel = path.relative(LAB, dir);
  if (fs.existsSync(path.join(dir, "app/src/data.ts"))) return { root: path.join(rel, "app"), cleanup: () => {} };
  if (!fs.existsSync(path.join(dir, "src"))) {
    console.error(`找不到 ${rel}。先執行：node practice-e/new.ts ${rel}`);
    process.exit(2);
  }
  const temp = fs.mkdtempSync(path.join(import.meta.dirname, "my-temp-")), cleanup = () => fs.rmSync(temp, { recursive: true, force: true });
  process.once("exit", cleanup); // 中途丟例外也不留下來
  assemble(temp, [...BASE, rel, ...extra]);
  return { root: path.join(path.relative(LAB, temp), "app"), cleanup };
}
/** 用開發版 React，才看得到警告；不壓縮，打包比較快。 */
export const buildBoard = (root: string): Promise<Built> => buildApp({ root, mode: "development", minify: false });
export const typesOf = (root: string): { ok: boolean; output: string } => typecheck([], root);
