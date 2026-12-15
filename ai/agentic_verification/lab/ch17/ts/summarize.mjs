// 讀 Stryker 的 JSON 報告（mutation-testing-report-schema），列出沒被殺掉的 mutant。
// 用法：node summarize.mjs reports/mutation.json
import fs from "node:fs";
const report = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const count = {};
for (const [file, { source, mutants }] of Object.entries(report.files)) {
  const lines = source.split("\n");
  for (const m of mutants) {
    count[m.status] = (count[m.status] ?? 0) + 1;
    if (m.status === "Killed" || m.status === "Timeout") continue;
    const { line, column } = m.location.start;
    const orig = lines[line - 1].trim();
    console.log(`${m.status.padEnd(10)} ${file}:${line}:${column} ${m.mutatorName.padEnd(22)} ${JSON.stringify(m.replacement)}  <- ${orig}`);
  }
}
console.log(count);
