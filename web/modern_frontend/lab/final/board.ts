// 把一份作答變成「可以打包的根目錄」。你的目錄本來就完整；solution 和 alt 只放改過的檔案，先疊起來再用。
import fs from "node:fs";
import path from "node:path";
import { LAB } from "../tools/build.ts";

const HERE = import.meta.dirname;
/** 參考解答不是從零寫的：前面各章留下的修改大半可以直接用，最後才疊自己的。 */
export const LAYERS: Record<string, string[]> = {
  solution: ["app", "answers/fixed", "ch21/app", "ch22/app", "ch27/app", "ch28/app", "ch29/app", "ch30/app", "ch35/app", "ch41/app", "ch42/app", "final/solution/app"],
  alt: ["app", "answers/fixed", "ch21/app", "ch27/app", "practice-e/starter", "practice-e/solution", "ch41/app", "ch42/app", "final/alt/app"],
};
const PAPERS = ["AUDIT.md", "DECISION.md", "release.ts", "evidence.ts", "exceptions.json", "tests"];

/** 疊完之後沒有人匯入的舊檔。留著會讓人以為還有作用，型別檢查也會報錯。 */
const UNUSED: Record<string, string[]> = { alt: ["useBookings.ts", "useLive.ts", "EditDialog.tsx"] };

/** 疊成完整的一份，寫到 dir。from 是 starter、solution 或 alt。 */
export function assemble(dir: string, from: string): void {
  for (const l of LAYERS[from] ?? ["app"]) fs.cpSync(path.join(LAB, l), path.join(dir, "app"), { recursive: true });
  for (const f of UNUSED[from] ?? []) fs.rmSync(path.join(dir, "app/src", f), { force: true });
  fs.cpSync(path.join(LAB, "shared"), path.join(dir, "shared"), { recursive: true });
  for (const f of PAPERS) fs.cpSync(path.join(HERE, from, f), path.join(dir, f), { recursive: true });
}

const temps = new Set<() => void>();
process.once("exit", () => { for (const cleanup of temps) cleanup(); }); // 中途丟例外也不留下來

export type Work = { dir: string; rel: string; root: string; cleanup: () => void };
/** given 可以是你的目錄，也可以是 final/solution、final/alt、final/starter。 */
export function open(given: string | undefined): Work {
  const dir = path.resolve(given ?? "final/my-board"), rel = path.relative(LAB, dir);
  if (fs.existsSync(path.join(dir, "app/src/main.tsx")) && !LAYERS[path.basename(dir)]) return { dir, rel, root: path.join(rel, "app"), cleanup: () => {} };
  if (path.dirname(dir) !== HERE || !fs.existsSync(path.join(dir, "release.ts"))) throw new Error(`找不到 ${rel}/app/src/main.tsx。先執行：node final/new.ts ${rel}`);
  const temp = fs.mkdtempSync(path.join(HERE, "my-temp-")), cleanup = () => { fs.rmSync(temp, { recursive: true, force: true }); temps.delete(cleanup); };
  temps.add(cleanup);
  assemble(temp, path.basename(dir));
  return { dir: temp, rel: path.relative(LAB, temp), root: path.join(path.relative(LAB, temp), "app"), cleanup };
}
