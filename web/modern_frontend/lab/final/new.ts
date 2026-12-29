// 建立你的工作目錄：一份完整的 v1，加上要填的文件。用法：node final/new.ts final/my-board [--from solution]
import fs from "node:fs";
import path from "node:path";
import { LAB } from "../tools/build.ts";
import { assemble } from "./board.ts";

const args = process.argv.slice(2), at = args.indexOf("--from"), from = at >= 0 ? (args[at + 1] ?? "") : "starter";
const dir = path.resolve((at === 0 ? args[2] : args[0]) ?? "final/my-board"), rel = path.relative(LAB, dir);
const stop = (why: string) => { console.error(why); process.exit(2); };
if (!["starter", "solution", "alt"].includes(from)) stop("--from 後面要寫 solution 或 alt");
if (fs.existsSync(dir)) stop(`${rel} 已經存在，沒有動它。要重來就換一個名字`);
if (path.dirname(rel) !== "final" || !path.basename(rel).startsWith("my-")) stop("目錄要放在 final/ 底下，名稱用 my- 開頭：這樣匯入各章工具的相對路徑才對，也不會進版本控制");
assemble(dir, from);
fs.writeFileSync(path.join(dir, "tsconfig.json"), `${JSON.stringify({ extends: "../../tsconfig.base.json", compilerOptions: { types: ["node", "vite/client"], paths: { "@app/*": ["./app/src/*"] } }, include: ["app/src", "tests", "*.ts"] }, null, 2)}\n`);
console.log(`建好了：${rel}\n先填 AUDIT.md 和 evidence.ts，再改 app/。隨時可以跑：node final/gate.ts ${rel}`);
