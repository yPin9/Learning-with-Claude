// 誰可以指派給誰？不背表格，叫 tsc 每一格都試一次。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { tsc } from "./lens.ts";

const TYPES = ["never", '"ready"', "string", "{}", "null", "unknown", "any"];
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "fe06-"));
try {
  const lines = TYPES.flatMap((from) => TYPES.map((to) => `{ const from = null! as ${from}; const to: ${to} = from; void to; }`));
  fs.writeFileSync(path.join(dir, "cells.ts"), `${lines.join("\n")}\nexport {};\n`);
  fs.writeFileSync(path.join(dir, "tsconfig.json"), JSON.stringify({ extends: path.resolve(import.meta.dirname, "../tsconfig.base.json"), compilerOptions: { types: [] }, files: ["cells.ts"] }));
  const bad = new Set(tsc(dir).errors.map((e) => e.line));
  const cell = (s: string): string => s + " ".repeat(9 - [...s].reduce((n, c) => n + (c > "\u2e80" ? 2 : 1), 0)); // 中文字佔兩格
  console.log(cell("從＼到") + TYPES.map(cell).join("").trimEnd());
  TYPES.forEach((from, i) => console.log(cell(from) + TYPES.map((_, j) => cell(bad.has(i * TYPES.length + j + 1) ? "-" : "可")).join("").trimEnd()));
  if (bad.size === 0) throw new Error("沒有任何一格失敗，這張表沒有量到東西");
} finally { fs.rmSync(dir, { recursive: true, force: true }); }
