#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";

const dir = path.resolve(process.argv[2]);
const repoRoot = path.resolve(process.argv[3] ?? path.join(dir, "../.."));
const problems = [];
const readme = fs.readFileSync(path.join(dir, "README.md"), "utf8");
// 只認課程資料夾裡的章節檔（./xx.md），不認子資料夾的連結（./lab/…md），避免把 lab 的文件當成章節
const order = [...readme.matchAll(/\]\(\.\/([^)#\s/]+\.md)\)/g)].map((m) => m[1]).filter((f, i, a) => a.indexOf(f) === i);

for (const f of order) if (!fs.existsSync(path.join(dir, f))) problems.push(`README links ${f}, which does not exist`);
for (const f of fs.readdirSync(dir).filter((f) => f.endsWith(".md") && f !== "README.md"))
  if (!order.includes(f)) problems.push(`${f} is not linked from README`);

order.forEach((f, i) => {
  const p = path.join(dir, f);
  if (!fs.existsSync(p) || f.startsWith("final-project-")) return;
  const last = fs.readFileSync(p, "utf8").trim().split("\n").at(-1);
  const next = last.match(/^→ \[.*\]\(\.\/([^)]+)\)$/)?.[1];
  if (next !== order[i + 1]) problems.push(`${f} points next to ${next ?? "nothing"}, README order says ${order[i + 1] ?? "nothing"}`);
});

const rel = path.relative(repoRoot, dir).split(path.sep).join("/");
const root = fs.readFileSync(path.join(repoRoot, "README.md"), "utf8");
if (!root.includes(`](./${rel}/README.md)`)) problems.push(`root README.md has no entry linking ./${rel}/README.md`);

for (const p of problems) console.log(p);
console.log(`${order.length} files in README order, ${problems.length} problems`);
process.exit(problems.length ? 1 : 0);
