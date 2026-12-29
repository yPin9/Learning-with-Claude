// 一個沒有型別的舊 .js 檔，四種接法。
import { spawnSync } from "node:child_process";
import path from "node:path";
import { HERE, show, tsc } from "./run-tsc.ts";

const at = (dir: string, ...args: string[]) => tsc(`js/${dir}`, ["--ignoreConfig", "--noEmit", "--skipLibCheck", "true", "--module", "esnext", "--moduleResolution", "bundler", ...args, "main.ts"]);
show("直接匯入", at("untyped"));
show("旁邊放一份手寫的 .d.ts", at("lying"));
const run = spawnSync(process.execPath, [path.join(HERE, "js/lying/main.ts")], { encoding: "utf8" });
console.log(`  執行印出：${run.stdout.trim()}`);
show("同一份 .d.ts 把型別名稱拼錯", at("typo"));
show("  關掉 skipLibCheck 再查", at("typo", "--skipLibCheck", "false"));
show("allowJs，讓 tsc 讀 .js 推論", at("inferred", "--allowJs"));
show("再加 checkJs，連 .js 也檢查", at("inferred", "--allowJs", "--checkJs"));
show("單檔加 // @ts-check 與 JSDoc", at("documented", "--allowJs"));
