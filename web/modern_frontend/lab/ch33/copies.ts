// 找出 node_modules 裡所有「React 傳輸協定」的程式，包括被別的套件複製進去、npm ls 看不到的。
import { spawnSync } from "node:child_process";
import { globSync, readFileSync } from "node:fs";

const ls = spawnSync("npm", ["ls", "--all", "--parseable"], { encoding: "utf8" }).stdout;
console.log(`npm ls 列出的 react-server-dom 套件：${ls.split("\n").filter((l) => l.includes("react-server-dom")).length} 個`);
const copies = globSync("node_modules/**/react-server-dom*/package.json");
if (!copies.length) throw new Error("一份都沒找到，檢查無效");
for (const file of copies) {
  const { name, version } = JSON.parse(readFileSync(file, "utf8")) as { name: string; version: string };
  console.log(`實際在磁碟上：${name} ${version}，位置 ${file.replace("/package.json", "")}`);
}
