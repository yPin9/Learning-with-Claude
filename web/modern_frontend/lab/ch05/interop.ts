// 同一個 CommonJS 套件，default 匯入會拿到什麼？比較 Node 與 Vite，以及匯入端有沒有標 "type": "module"。
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { build } from "vite";

const dir = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "ch05-")));
const write = (f: string, s: string) => { fs.mkdirSync(path.dirname(path.join(dir, f)), { recursive: true }); fs.writeFileSync(path.join(dir, f), s); };
// 很多套件是這樣發布的：原本寫 export default，再由工具轉成 CommonJS，並留下 __esModule 記號。
write("node_modules/old-date/package.json", '{ "name": "old-date", "version": "1.0.0", "main": "index.js" }');
write("node_modules/old-date/index.js", 'Object.defineProperty(exports, "__esModule", { value: true });\nexports.default = () => "2026-12-02";\n');
const code = 'import today from "old-date";\nconsole.log(typeof today === "function" ? "函式" : `物件，鍵是 ${Object.keys(today)}`);\n';
write("marked/package.json", '{ "type": "module" }');
write("marked/main.js", code);
write("unmarked/package.json", "{}");
write("unmarked/main.js", code);
const node = (file: string) => {
  const r = spawnSync(process.execPath, [path.join(dir, file)], { encoding: "utf8" });
  if (r.status !== 0) throw new Error(r.stderr);
  return r.stdout.trim();
};
try {
  console.log(`Node，匯入端是 ES 模組：${node("marked/main.js")}`);
  for (const [who, name] of [["marked", '有標 "type": "module"'], ["unmarked", "沒有標"]] as const) {
    await build({ root: path.join(dir, who), configFile: false, logLevel: "error", build: { lib: { entry: "main.js", formats: ["es"], fileName: () => "out.mjs" }, outDir: "dist", minify: false } });
    console.log(`Vite，匯入端${name}：${node(`${who}/dist/out.mjs`)}`);
  }
} finally { fs.rmSync(dir, { recursive: true, force: true }); }
