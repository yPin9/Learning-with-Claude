// moduleResolution 要對應「誰來找檔案」。選錯會看到什麼？
import { spawnSync } from "node:child_process";
import path from "node:path";
import { HERE, show, tsc } from "./run-tsc.ts";

const at = (...args: string[]) => tsc("resolve", ["--ignoreConfig", "--noEmit", "--types", "node", ...args, "main.ts"]);
show("node（舊專案常見）", at("--module", "esnext", "--moduleResolution", "node"));
show("nodenext", at("--module", "nodenext"));
show("bundler", at("--module", "esnext", "--moduleResolution", "bundler"));
const node = spawnSync(process.execPath, [path.join(HERE, "resolve/main.ts")], { encoding: "utf8" });
console.log(`同一個檔案交給 Node：結束碼 ${node.status}，${/code: '(\w+)'/.exec(node.stderr)?.[1] ?? "沒有錯誤"}`);
