// 重試的兩種設定、兩種快照各抓到什麼、分片怎麼切。
import { execFile } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { promisify } from "node:util";
import { LAB } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { runPw } from "./run-pw.ts";

const config = "--config=ch37/extra.config.ts", WORD: Record<string, string> = { expected: "通過", flaky: "重試才過", unexpected: "失敗" };
const outcomes: string[] = [], two = "--workers=2"; // 一次跑兩批，每批兩個 worker
const modes = [["一律重試 2 次", "2"], ["只有連線錯誤才重試", "rules"]] as const;
const runs = await Promise.all(modes.map(([, RETRY]) => runPw([config, "retry", two], { RETRY })));
for (const [i, { code, cases }] of runs.entries()) {
  outcomes.push(`${code} ${cases.map((c) => c.status).join()}`);
  console.log(`${modes[i]![0]}：結束代碼 ${code}\n${cases.map((c) => `  ${c.title}　→ ${WORD[c.status]}（跑了 ${c.attempts.length} 次）`).join("\n")}`);
}
check("條件重試放過環境的錯，留下產品的錯", outcomes[0] === "0 flaky,flaky" && outcomes[1] === "1 flaky,unexpected");

const SHOTS = fs.mkdtempSync(path.join(os.tmpdir(), "feshot-")), seen: string[] = [];
const look = (overlay: string, ...more: string[]) => runPw([config, "look", two, ...more], { SHOTS, OVERLAYS: `answers/fixed,ch37/soon${overlay}` });
try {
  await look("", "--update-snapshots=missing");
  console.log(`基準檔：${fs.readdirSync(SHOTS).join("、")}`);
  const changes = [["沒有改", ""], ["CSS 讓板子蓋住清單", ",ch36/changes/covered"], ["按鈕的名稱被改成「刪除附件」", ",ch37/renamed"]] as const;
  for (const [i, { cases }] of (await Promise.all(changes.map(([, o]) => look(o)))).entries()) {
    const color = cases.map((c) => (c.status === "expected" ? "綠" : "紅"));
    seen.push(color.join(""));
    console.log(`${changes[i]![0]}：${cases.map((c, j) => `${c.title} ${color[j]}`).join("、")}`);
  }
} finally { fs.rmSync(SHOTS, { recursive: true, force: true }); }
check("兩種快照各抓到一種", seen.join() === "綠綠,紅綠,綠紅");
check("登入一次，狀態可以重用", (await runPw([config, "login"])).code === 0);

const list = promisify(execFile);
async function count(whole: boolean): Promise<number[]> {
  return Promise.all([1, 2].map(async (i) => {
    const r = await list(process.execPath, ["node_modules/@playwright/test/cli.js", "test", "--config=ch37", "--list", `--shard=${i}/2`], { cwd: LAB, env: { ...process.env, WHOLE_FILES: whole ? "1" : "" } });
    return Number(/Total: (\d+) test/.exec(r.stdout)?.[1] ?? 0);
  }));
}
const byTest = await count(false), byFile = await count(true), sum = (a: number[]) => a.reduce((x, y) => x + y, 0);
console.log(`分成 2 片：以測試為單位 ${byTest.join("、")} 個；以檔案為單位 ${byFile.join("、")} 個`);
check("兩種切法都沒有漏掉測試", sum(byTest) === 5 && sum(byFile) === 5);
finish();
