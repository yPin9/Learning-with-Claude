// 印出一個檔案編譯後的樣子。用法：node ch39/compile.ts [檔案]
import fs from "node:fs";
import path from "node:path";
import { transformSync } from "@babel/core";

const file = path.resolve(process.argv[2] ?? path.join(import.meta.dirname, "before.tsx"));
const out = transformSync(fs.readFileSync(file, "utf8"), {
  filename: file, configFile: false, babelrc: false, parserOpts: { plugins: ["jsx", "typescript"] }, plugins: [["babel-plugin-react-compiler", {}]],
});
if (!out?.code?.includes("react/compiler-runtime")) throw new Error("沒有任何函式被編譯");
console.log(out.code);
