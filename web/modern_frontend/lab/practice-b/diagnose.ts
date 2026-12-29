// 四種常見的寫法問題，各會讓哪幾項變紅？教材的「從變紅的項目反推原因」由它產生。
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const HERE = import.meta.dirname;
const answer = fs.readFileSync(path.join(HERE, "solution/client.ts"), "utf8");
const MISTAKES: [string, [string, string][]][] = [
  ["路由表標成 Record<string, Route>", [["const routes = {", "const routes: Record<string, Route> = {"], ["} satisfies Record<`${Method} /${string}`, Route>;", "};"]]],
  ["body 直接 JSON.stringify", [["route.body.parse(options.body)", "options.body"]]],
  ["直接 await res.json()", [["text = await res.text();", "text = JSON.stringify(await res.json());"]]],
  ["忘記接上 query", [["baseUrl + path + query", "baseUrl + path"]]],
];
for (const [name, edits] of MISTAKES) {
  let code = answer;
  for (const [from, to] of edits) {
    if (!code.includes(from)) throw new Error(`解答改過了，「${name}」找不到：${from}`);
    code = code.replace(from, to);
  }
  const dir = fs.mkdtempSync(path.join(HERE, "my-mistake-"));
  try {
    fs.writeFileSync(path.join(dir, "client.ts"), code);
    const r = spawnSync(process.execPath, [path.join(HERE, "check.ts"), dir], { encoding: "utf8" });
    console.log(name);
    for (const l of r.stdout.split("\n")) if (l.startsWith("失敗")) console.log(`  ${l.slice(0, 150)}`);
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
}
