// 想升級某個套件之前，先看誰對它的版本有要求。node ch44/peers.ts react vite typescript
import fs from "node:fs";
import path from "node:path";

const root = path.resolve(import.meta.dirname, "../node_modules"), wanted = process.argv.slice(2);
type Pkg = { name: string; version: string; peerDependencies?: Record<string, string>; peerDependenciesMeta?: Record<string, { optional?: boolean }> };
const all = fs.globSync(["*/package.json", "@*/*/package.json"], { cwd: root }).map((f) => JSON.parse(fs.readFileSync(path.join(root, f), "utf8")) as Pkg);
for (const name of wanted) {
  console.log(`${name} ${all.find((p) => p.name === name)?.version ?? "（沒裝）"}`);
  for (const p of all.toSorted((a, b) => a.name.localeCompare(b.name))) {
    const range = p.peerDependencies?.[name];
    if (range) console.log(`  ${p.name} ${p.version}：${range}${p.peerDependenciesMeta?.[name]?.optional ? "（選用）" : ""}`);
  }
}
