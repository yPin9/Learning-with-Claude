// 檢查器自己可靠嗎？把解答弄壞五種，每一種都要變紅。
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const HERE = import.meta.dirname;
const answer = fs.readFileSync(path.join(HERE, "solution/client.ts"), "utf8");
const BREAKS: [string, string, string][] = [
  ["不檢查回應，直接相信", "const parsed = route.response.safeParse(json);", "const parsed = { success: true as boolean, data: json, error: { issues: [] as { path: string[] }[] } };"],
  ["不檢查錯誤的格式", "return failure.success ? { ok: false, error: failure.data } : unreadable([\"錯誤格式不認得\"]);", "return { ok: false, error: (failure.data ?? json) as Failure };"],
  ["參數沒有編碼", "return encodeURIComponent(value);", "return String(value);"],
  ["options 的型別放寬", "...args: Args<K>)", "...args: [options?: Loose])"],
  ["回傳型別寫死成 any", "Promise<Result<Output<K>>>", "Promise<any>"],
];
let missed = 0;
for (const [name, from, to] of BREAKS) {
  if (!answer.includes(from)) throw new Error(`解答改過了，找不到「${name}」要換掉的那一行`);
  const dir = fs.mkdtempSync(path.join(HERE, "my-broken-"));
  try {
    fs.writeFileSync(path.join(dir, "client.ts"), answer.replace(from, to));
    const r = spawnSync(process.execPath, [path.join(HERE, "check.ts"), dir], { encoding: "utf8" });
    const red = r.stdout.split("\n").filter((l) => l.startsWith("失敗"));
    if (r.status === 0 || red.length === 0) missed++;
    console.log(`${name}：${red.length} 項變紅`);
    for (const l of red) console.log(`  ${l.slice(0, 110)}`);
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
}
console.log(missed ? `有 ${missed} 種壞法沒被抓到` : `${BREAKS.length} 種壞法都抓得到`);
process.exitCode = missed ? 1 : 0;
