// 用詞表檢查：掃 public/ 裡所有會被使用者看到的中文，找出該換的詞與外露的代碼。
// 用法：node ch13/lint_words.mjs --public app/public
import fs from "node:fs";
import path from "node:path";

const i = process.argv.indexOf("--public");
const dir = i > 0 ? process.argv[i + 1] : "ch13/public";
const { terms, code } = JSON.parse(fs.readFileSync(new URL("./glossary.json", import.meta.url), "utf8"));
const HAN = /\p{Script=Han}/u;
const lineOf = (text, at) => text.slice(0, at).split("\n").length;
const blank = (s) => s.replace(/[^\n]/g, " "); // 去掉註解與程式，但保留行號

export function strings(file) { // 回傳 [行號, 文字]
  const text = fs.readFileSync(file, "utf8"), out = [];
  if (file.endsWith(".html")) {
    const t = text.replace(/<!--[\s\S]*?-->|<script[\s\S]*?<\/script>|<style[\s\S]*?<\/style>/g, blank);
    for (const m of t.matchAll(/>([^<]+)</g)) out.push([lineOf(t, m.index), m[1].trim()]);
    for (const m of t.matchAll(/(?:placeholder|aria-label|alt|title)="([^"]+)"/g)) out.push([lineOf(t, m.index), m[1]]);
  } else { // JS：先認註解，再認三種引號，順序不能反
    for (const m of text.matchAll(/\/\/.*|\/\*[\s\S]*?\*\/|"((?:\\.|[^"\\\n])*)"|'((?:\\.|[^'\\\n])*)'|`((?:\\.|[^`\\])*)`/g)) {
      const s = m[1] ?? m[2] ?? m[3];
      if (s) out.push([lineOf(text, m.index), s]);
    }
  }
  return out.filter(([, s]) => HAN.test(s)) // 沒有中文的字串多半是鍵值與路徑，不看
    .sort((a, b) => a[0] - b[0]);
}

export function check(s) {
  const bad = [];
  for (const t of terms) {
    const rest = (t.allow ?? []).reduce((x, a) => x.replaceAll(a, ""), s);
    for (const w of t.avoid) if (t.whole ? rest === w : rest.includes(w)) bad.push([w, t.use]);
  }
  if (new RegExp(code).test(s) && !s.includes("客服")) bad.push(["代碼", "代碼只在請使用者聯絡客服時出現"]);
  return bad;
}

if (import.meta.main) {
  const files = fs.readdirSync(dir).filter((f) => /\.(html|js)$/.test(f)).sort();
  const seen = new Map();
  let total = 0, n = 0;
  for (const f of files) for (const [line, s] of strings(path.join(dir, f))) {
    total++;
    for (const [w, use] of check(s)) {
      n++;
      const key = `「${s}」有「${w}」→ ${use}`;
      seen.set(key, [...(seen.get(key) ?? []), `${f}:${line}`]);
    }
  }
  console.log(`${dir}：${files.length} 個檔案，${total} 段文字`);
  for (const [k, at] of seen) console.log(`  ${k}（${at.length > 2 ? `${at.length} 處` : at.join("、")}）`);
  console.log(`  要改 ${n} 處，去掉重複是 ${seen.size} 種`);
  process.exitCode = n ? 1 : 0;
}
