// 建立你的工作目錄：一份完整、可以直接改的 app。用法：node practice-e/new.ts practice-e/my-board
import fs from "node:fs";
import path from "node:path";
import { LAB } from "../tools/build.ts";
import { assemble, BASE } from "./board.ts";

const dir = path.resolve(process.argv[2] ?? "practice-e/my-board"), rel = path.relative(LAB, dir);
if (fs.existsSync(dir)) {
  console.error(`${rel} 已經存在，沒有動它。要重來就換一個名字（my- 開頭的目錄不會進版本控制）`);
  process.exit(2);
}
assemble(dir, BASE);
fs.writeFileSync(path.join(dir, "tsconfig.json"), `${JSON.stringify({ extends: path.relative(dir, path.join(LAB, "tsconfig.base.json")), include: ["app/src"] }, null, 2)}\n`);
console.log(`建好了：${rel}\n要寫的是 ${rel}/app/src/data.ts，旁邊可以加別的檔案`);
