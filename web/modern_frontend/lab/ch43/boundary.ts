// 套件邊界檢查與影響範圍。用法：node ch43/boundary.ts [workspace 目錄]；不給目錄時跑示範與自我檢查。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const LAYERS = ["domain", "ui", "feature", "app"]; // 只能往左邊依賴
type Package = { name: string; dir: string; layer: string; deps: string[] };

export function packages(root: string): Package[] {
  const base = path.resolve(root, "packages"); // 一律用絕對路徑，不然下面判斷「有沒有走出套件」會看錯
  const list = fs.readdirSync(base).filter((d) => fs.existsSync(path.join(base, d, "package.json"))).map((d): Package => {
    const j = JSON.parse(fs.readFileSync(path.join(base, d, "package.json"), "utf8")) as { name: string; layer?: string; dependencies?: Record<string, string> };
    if (!j.layer || !LAYERS.includes(j.layer)) throw new Error(`${j.name} 沒有標 layer，無法判斷方向`);
    return { name: j.name, dir: path.join(base, d), layer: j.layer, deps: Object.keys(j.dependencies ?? {}) };
  });
  if (!list.length) throw new Error(`${base} 裡沒有套件`);
  return list;
}

export function violations(root: string): string[] {
  const all = packages(root), out: string[] = [];
  let seen = 0;
  for (const p of all) for (const f of fs.readdirSync(p.dir, { recursive: true, encoding: "utf8" }).filter((n) => /\.(js|ts|tsx)$/.test(n))) {
    const file = path.join(p.dir, f), where = path.relative(path.resolve(root), file);
    for (const [, from = ""] of fs.readFileSync(file, "utf8").matchAll(/(?:from\s+|import\s*\(?\s*)["']([^"']+)["']/g)) {
      seen++;
      if (from.startsWith(".")) {
        if (!path.resolve(path.dirname(file), from).startsWith(p.dir + path.sep)) out.push(`${where}：用相對路徑走出套件（${from}）`);
        continue;
      }
      const name = from.split("/").slice(0, from.startsWith("@") ? 2 : 1).join("/"), to = all.find((x) => x.name === name);
      if (!p.deps.includes(name)) out.push(`${where}：用了 ${name}，package.json 沒有宣告`);
      if (!to) continue; // 外部套件只查有沒有宣告
      if (from !== name) out.push(`${where}：伸手進 ${name} 的內部檔案（${from}）`);
      if (LAYERS.indexOf(to.layer) >= LAYERS.indexOf(p.layer)) out.push(`${where}：${p.layer} 不能依賴 ${to.layer}（${name}）`);
    }
  }
  if (!seen) throw new Error("一條匯入都沒讀到，檢查無效");
  return out;
}

/** 改了某個套件，誰要跟著重測：沿著宣告的依賴往上游走到底。 */
export function affected(root: string, changed: string): string[] {
  const all = packages(root), hit = new Set([changed]);
  if (!all.some((p) => p.name === changed)) throw new Error(`沒有 ${changed} 這個套件`);
  for (let size = 0; size !== hit.size;) { size = hit.size; for (const p of all) if (p.deps.some((d) => hit.has(d))) hit.add(p.name); }
  return [...hit].sort();
}

if (import.meta.main) {
  const given = process.argv[2], demo = path.join(import.meta.dirname, "mono");
  const found = violations(given ?? demo);
  console.log(found.length ? found.join("\n") : `邊界檢查通過：${packages(given ?? demo).length} 個套件`);
  if (given) process.exitCode = found.length ? 1 : 0;
  else {
    if (found.length) throw new Error("示範用的工作區應該是乾淨的");
    const BREAKS: [string, string][] = [
      ["report/src/a.js", 'import { badge } from "@bei/ui";'],
      ["board/src/b.js", 'import { badge } from "@bei/ui/src/badge.js";'],
      ["report/src/c.js", 'import { line } from "../../board/src/index.js";'],
      ["domain/src/d.js", 'import { badge } from "@bei/ui";'],
    ];
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ch43-"));
    try {
      for (const [file, code] of BREAKS) {
        fs.cpSync(demo, tmp, { recursive: true });
        fs.writeFileSync(path.join(tmp, "packages", file), code);
        const hits = violations(tmp);
        if (!hits.length) throw new Error(`${file} 應該被抓到`);
        console.log(hits.join("\n"));
        fs.rmSync(path.join(tmp, "packages", file));
      }
    } finally { fs.rmSync(tmp, { recursive: true, force: true }); }
    for (const name of ["@bei/domain", "@bei/ui", "@bei/report"]) console.log(`改 ${name} → 重測 ${affected(demo, name).join("、")}`);
  }
}
