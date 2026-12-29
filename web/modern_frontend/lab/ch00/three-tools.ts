// 同一個有型別錯誤的檔案，交給三個工具：Node、Vite（Oxc）、tsc。
import { spawnSync } from "node:child_process";
import path from "node:path";
import { transformWithOxc } from "vite";
import fs from "node:fs";
import { LAB } from "../tools/build.ts";

const run = (args: string[]) => {
  const r = spawnSync(process.execPath, args, { cwd: LAB, encoding: "utf8" });
  return { code: r.status, out: (r.stdout + r.stderr).trim() };
};
const node = run(["ch00/wrong.ts"]);
console.log(`[Node] 結束碼 ${node.code}\n${node.out}`);

const file = path.join(LAB, "ch00/wrong.ts");
const { code } = await transformWithOxc(fs.readFileSync(file, "utf8"), file);
console.log(`[Vite] 轉換成功，型別標註${/: Room|: number/.test(code) ? "還在" : "全部拿掉了"}\n${code.trim().split("\n").filter((l) => l.startsWith("const")).join("\n")}`);

const tsc = run(["node_modules/typescript/bin/tsc", "-p", "ch00/tsconfig.json"]);
console.log(`[tsc] 結束碼 ${tsc.code}\n${tsc.out}`);

const en = run(["ch00/enum.ts"]);
console.log(`[Node 遇到 enum] 結束碼 ${en.code}\n${en.out.split("\n").find((l) => l.includes("SyntaxError")) ?? en.out}`);
if (node.code !== 0 || tsc.code === 0 || en.code === 0) process.exitCode = 1;
