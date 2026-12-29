// 健檢 flags.json：過期、沒人負責、同層重疊、共用鹽、程式與登記對不上。用法：node ch33/lint_flags.mjs
import fs from "node:fs";
import path from "node:path";
const here = import.meta.dirname, TODAY = "2026-12-02"; // 案例的「現在」
const flags = Object.entries(JSON.parse(fs.readFileSync(path.join(here, "flags.json"), "utf8")));
const used = new Map();
for (const f of fs.readdirSync(path.join(here, "sample")))
  for (const [, k] of fs.readFileSync(path.join(here, "sample", f), "utf8").matchAll(/\bflag\("([^"]+)"\)/g)) used.set(k, [...(used.get(k) ?? []), f]);

const bad = [], say = (k, t) => bad.push(`${k}：${t}`);
for (const [k, f] of flags) {
  if (!f.owner) say(k, "沒有負責人");
  const temp = ["release", "experiment"].includes(f.kind);
  if (temp && !f.remove) say(k, "沒寫結束後要刪什麼");
  if (temp && f.expires < TODAY) say(k, `${f.expires} 就該移除${f.rollout === 1 ? "，而且早就全開" : ""}`);
  if (!temp && f.review < TODAY) say(k, "過了複查日");
  if (!used.has(k)) say(k, "程式裡沒有用到，可以從登記表刪掉");
}
for (const k of used.keys()) if (!flags.some(([n]) => n === k)) say(k, `${used.get(k)} 用到，但沒有登記`);
flags.forEach(([a, x], i) => flags.slice(i + 1).forEach(([b, y]) => {
  if (x.salt && x.salt === y.salt) say(`${a} 與 ${b}`, "共用同一把鹽");
  if (x.layer && x.layer === y.layer && x.unit !== y.unit) say(`${a} 與 ${b}`, "同一層卻用不同的分組單位，互斥不成立");
  if (x.layer && x.layer === y.layer && Math.max(x.slice[0], y.slice[0]) < Math.min(x.slice[1], y.slice[1])) say(`${a} 與 ${b}`, "同一層的範圍重疊");
}));
const live = flags.filter(([, f]) => ["release", "experiment"].includes(f.kind)).length;
console.log(bad.map((b) => `  ${b}`).join("\n"));
console.log(`  登記 ${flags.length} 個，問題 ${bad.length} 個；暫時性的 ${live} 個，光是它們就有 ${2 ** live} 種組合`);
process.exitCode = bad.length ? 1 : 0;
