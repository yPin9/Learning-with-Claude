// 「0 個錯誤」是沒有錯，還是沒有檢查？
import { show, tsc } from "./run-tsc.ts";

const count = (config: string): number => tsc("missed", ["-p", config, "--listFilesOnly"]).output.split("\n").filter((f) => f && !f.includes("node_modules")).length;
for (const [name, config] of [["include 漏了 scripts", "tsconfig.json"], ["include 拼成 script", "tsconfig.typo.json"], ["include 全部拼錯", "tsconfig.empty.json"], ["兩個目錄都列進來", "tsconfig.full.json"]] as const) {
  show(name, tsc("missed", ["-p", config]));
  if (config !== "tsconfig.empty.json") console.log(`  實際檢查了 ${count(config)} 個檔案`);
}
show("指定單一檔案", tsc("missed", ["scripts/broken.ts"]));
show("總設定檔，用 tsc", tsc("split", []));
