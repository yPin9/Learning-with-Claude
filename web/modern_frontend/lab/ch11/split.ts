// 前端與後端各自的執行環境不同，拆成幾個專案，讓設定檔擋住用錯的全域變數。
import fs from "node:fs";
import path from "node:path";
import { HERE, show, tsc } from "./run-tsc.ts";

// 在副本上做，才能改檔案又不弄髒 repo。副本要留在 lab 底下，才找得到 node_modules。
const dir = fs.mkdtempSync(path.join(HERE, "my-split-"));
process.once("exit", () => fs.rmSync(dir, { recursive: true, force: true }));
fs.cpSync(path.join(HERE, "split"), dir, { recursive: true });
const edit = (file: string, from: string, to: string): void => {
  const f = path.join(dir, file), text = fs.readFileSync(f, "utf8");
  if (!text.includes(from)) throw new Error(`${file} 裡找不到 ${from}`);
  fs.writeFileSync(f, text.replace(from, to));
};
const rebuilt = (): string => {
  const { output, code } = tsc(dir, ["-b", "--verbose"]);
  if (code !== 0) throw new Error(output);
  return [...output.matchAll(/Building project '(\w+)\//g)].map((m) => m[1]).join("、") || "沒有";
};
show("全部放同一個專案", tsc(dir, ["-p", "tsconfig.one.json"]));
show("拆成三個專案（tsc -b）", tsc(dir, ["-b"]));
edit("app/main.ts", 'process.env.ROOM ?? "Tokyo"', '"Tokyo"');
edit("server/main.ts", ", document.title", "");
console.log(`修好兩處，重新檢查的專案：${rebuilt()}`);
console.log(`什麼都沒改，重新檢查的專案：${rebuilt()}`);
edit("shared/label.ts", "會議室 ", "Room ");
console.log(`改 shared 的函式內容，重新檢查的專案：${rebuilt()}`);
edit("shared/label.ts", "(name: string)", "(name: string, floor = 1)");
console.log(`改 shared 的函式簽名，重新檢查的專案：${rebuilt()}`);
