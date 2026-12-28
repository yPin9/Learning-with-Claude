// 在 token 層檢查對比：還沒有任何畫面，就知道哪一組顏色不能用。不合格時 exit 1。
// 用法：node ch28/contrast.mjs [--set color.action=palette.blue-300]（試改亮色主題的一個語意 token）
import fs from "node:fs";
import path from "node:path";

const read = (n) => JSON.parse(fs.readFileSync(path.join(import.meta.dirname, "tokens", `${n}.tokens.json`), "utf8"));
const at = (tree, dotted) => dotted.split(".").reduce((o, k) => o?.[k], tree);
const lum = ({ components }) => { const [r, g, b] = components.map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4)); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const resolve = (tree, name) => { const v = at(tree, name)?.$value; if (v === undefined) throw new Error(`沒有這個 token：${name}`); return typeof v === "string" ? resolve(tree, v.slice(1, -1)) : v; };

const pairs = JSON.parse(fs.readFileSync(path.join(import.meta.dirname, "pairs.json"), "utf8"));
const set = process.argv[process.argv.indexOf("--set") + 1]?.split("=");
let bad = 0;
for (const theme of ["light", "dark"]) {
  const tree = { ...read("primitive"), ...read(`semantic.${theme}`) };
  if (theme === "light" && process.argv.includes("--set")) at(tree, set[0]).$value = `{${set[1]}}`;
  for (const [fg, bg, min, what] of pairs) {
    const [a, b] = [fg, bg].map((n) => lum(resolve(tree, n))).sort((x, y) => y - x);
    const ratio = (a + 0.05) / (b + 0.05), ok = ratio >= min;
    if (!ok) bad++;
    console.log(`${ok ? "通過" : "不合格"}  ${theme.padEnd(5)} ${ratio.toFixed(2).padStart(5)}:1（要 ${min}） ${what}：${fg} 對 ${bg}`);
  }
}
console.log(`${pairs.length * 2} 組，${bad} 組不合格`);
process.exitCode = bad ? 1 : 0;
