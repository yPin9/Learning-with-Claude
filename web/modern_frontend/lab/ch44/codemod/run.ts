import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { check, finish } from "../../tools/check.ts";
import { migrate } from "./codemod.ts";

const LAB = path.resolve(import.meta.dirname, "../.."), from = path.join(import.meta.dirname, "before"), files = fs.readdirSync(from);
const dir = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "ch44-mod-")));
fs.symlinkSync(path.join(LAB, "node_modules"), path.join(dir, "node_modules"), "dir");
fs.copyFileSync(path.join(LAB, "tsconfig.base.json"), path.join(dir, "tsconfig.json"));
const write = (change: (f: string, code: string) => string) => { for (const f of files) fs.writeFileSync(path.join(dir, f), change(f, fs.readFileSync(path.join(from, f), "utf8"))); };
const errors = () => (spawnSync(process.execPath, [path.join(LAB, "node_modules/typescript/bin/tsc"), "-p", dir], { encoding: "utf8" }).stdout.match(/error TS\d+/g) ?? []).length;
try {
  write((_, code) => code);
  console.log(`換之前，型別錯誤 ${errors()} 個`);
  write((_, code) => code.replaceAll("react-router-dom", "react-router"));
  const plain = fs.readFileSync(path.join(dir, "main.tsx"), "utf8").split("\n")[0], help = fs.readFileSync(path.join(dir, "links.ts"), "utf8").split("\n")[2];
  console.log(`全文取代：型別錯誤 ${errors()} 個\n  ${plain}\n  ${help}`);
  const manual: string[] = [];
  write((f, code) => { const r = migrate(f, code); manual.push(...r.manual); return r.code; });
  const left = errors();
  console.log(`codemod：型別錯誤 ${left} 個`);
  for (const f of ["main.tsx", "Nav.tsx", "links.ts"]) console.log(`--- ${f}\n${fs.readFileSync(path.join(dir, f), "utf8").split("\n").slice(0, f === "main.tsx" ? 2 : f === "Nav.tsx" ? 5 : 3).join("\n")}`);
  console.log("--- 留給人處理");
  for (const m of manual) console.log(m);
  check("剩下的型別錯誤都列在清單上", left === manual.length && manual.length === 1);
  const again = files.every((f) => { const code = fs.readFileSync(path.join(dir, f), "utf8"); return migrate(f, code).code === code; });
  check("再跑一次不會改任何東西", again);
} finally { fs.rmSync(dir, { recursive: true, force: true }); }
finish();
