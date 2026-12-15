#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const BANNED = ["只需要", "很簡單", "顯然", "simply", "trivially", "obviously"];
const RANGE = { chapter: [300, 550], practice: [400, 600], final: [500, 700] };

export function checkChapter(file) {
  const text = fs.readFileSync(file, "utf8");
  const lines = text.split("\n");
  const base = path.basename(file);
  const kind = base.startsWith("practice-") ? "practice" : base.startsWith("final-project-") ? "final" : "chapter";
  const problems = [];
  const fail = (n, msg) => problems.push(`${base}:${n}: ${msg}`);

  if (!/^# (Ch \d+|練習 [A-Z]|Final Project) — /.test(lines[0])) fail(1, "title is not '# Ch N — ...', '# 練習 X — ...', or '# Final Project — ...'");
  if (!lines.slice(0, 6).some((l) => l.startsWith("> **目標**："))) fail(1, "no '> **目標**：' blockquote near the top");

  const [lo, hi] = RANGE[kind];
  if (lines.length < lo) fail(lines.length, `${lines.length} lines, under the ${kind} minimum of ${lo}`);
  if (lines.length > hi) fail(lines.length, `${lines.length} lines, over the ${kind} maximum of ${hi}`);

  const h2 = lines.map((l, i) => [l, i + 1]).filter(([l]) => l.startsWith("## "));
  const has = (re) => h2.find(([l]) => re.test(l));
  if (!has(/^## 自我檢核/)) fail(1, "no '## 自我檢核' section");
  if (kind !== "practice" && !has(/^## 延伸閱讀/)) fail(1, "no '## 延伸閱讀' section");
  if (kind === "chapter") {
    for (const [name, re] of [["踩雷集錦", /^## 踩雷集錦/], ["進階", /^## 進階/]]) if (!has(re)) fail(1, `no '## ${name}' section`);
    const trap = has(/^## 踩雷集錦/);
    if (trap) {
      const end = h2.find(([, n]) => n > trap[1])?.[1] ?? lines.length;
      const items = lines.slice(trap[1], end - 1).filter((l) => /^(\d+\. |- \*\*|\*\*)/.test(l)).length;
      if (items < 3) fail(trap[1], `踩雷集錦 has ${items} numbered items, needs at least 3 (numbered, bold bullet, or bold lead-in)`);
    }
  }
  if (kind === "practice") {
    if (!/<details>/.test(text)) fail(1, "reference solution is not folded in <details>");
    if (!has(/^## (測試用例|如果你卡住了)/)) fail(1, "no 測試用例 or 如果你卡住了 section");
  }
  const check = has(/^## 自我檢核/);
  if (check && !lines.slice(check[1]).some((l) => /^- \[ \] /.test(l))) fail(check[1], "自我檢核 has no '- [ ]' items");

  let fence = false;
  lines.forEach((l, i) => {
    if (l.trimStart().startsWith("```")) { fence = !fence; return; }
    if (fence || l.includes("allow-banned:")) return;
    for (const w of BANNED) if (l.includes(w)) fail(i + 1, `banned word "${w}"`);
    const prose = l.replace(/`[^`]*`/g, "");
    for (const [, href] of prose.matchAll(/\]\((\.{1,2}\/[^)\s#]+)(?:#[^)]*)?\)/g))
      if (!fs.existsSync(path.resolve(path.dirname(file), href))) fail(i + 1, `link ${href} does not resolve`);
  });
  if (fence) fail(lines.length, "unclosed code fence");

  // agentic_verification: the first code block of each language in a file must have a
  // "> **語法速讀（<lang>）**" gloss within the 20 lines above it, so readers who don't
  // know that language can follow. Later blocks that add new constructs should gloss too
  // (not machine-checked).
  const GLOSSED = { python: "Python", py: "Python", typescript: "TypeScript", ts: "TypeScript",
    javascript: "JavaScript", js: "JavaScript", rust: "Rust", go: "Go", dafny: "Dafny", lean: "Lean",
    tla: "TLA+", java: "Java", c: "C", smt2: "SMT-LIB", yaml: "YAML", toml: "TOML", p: "P", ql: "QL", lean4: "Lean", c: "C" };
  const seen = new Set();
  let inside = false;
  lines.forEach((l, i) => {
    const m = l.trimStart().match(/^```(\w+)?/);
    if (!m) return;
    if (inside) { inside = false; return; }
    inside = true;
    const lang = GLOSSED[(m[1] || "").toLowerCase()];
    if (!lang || seen.has(lang)) return;
    seen.add(lang);
    const above = lines.slice(Math.max(0, i - 20), i);
    if (!above.some((a) => a.startsWith("> **語法速讀")))
      fail(i + 1, `first ${lang} block has no '> **語法速讀（${lang}）**' gloss in the 20 lines above`);
  });

  const last = lines.filter((l) => l.trim()).at(-1) ?? "";
  if (kind !== "final" && !/^→ \[.+\]\(\.\/.+\.md\)$/.test(last)) fail(lines.length, "does not end with '→ [next](./file.md)'");
  return problems;
}

if (process.argv[1] && import.meta.url === pathToFileURL(fs.realpathSync(process.argv[1])).href) {
  const files = process.argv.slice(2);
  let total = 0;
  for (const f of files) { const p = checkChapter(f); total += p.length; for (const x of p) console.log(x); }
  console.log(`${files.length} files, ${total} problems`);
  process.exit(total ? 1 : 0);
}
