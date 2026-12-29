// 把評審發現的錯改寫成規則：畫面上寫的數字，要和後端實際執行的規則一致。
// 用法：node ch37/facts.mjs --public 目錄。上限與時段是拿後端的 validate() 試出來的，不另外抄一份。
import fs from "node:fs";
import path from "node:path";
import { ROOMS, validate } from "../app/server.mjs";
import { strings } from "../ch13/lint_words.mjs";

const dir = process.argv[process.argv.indexOf("--public") + 1];
const hh = (h) => `${String(h).padStart(2, "0")}:00`;
const ok = (start, end) => !validate({ room: "seoul", title: "x", date: "2026-12-10", start, end }, []);
const hours = [...Array(24).keys()];
const maxHours = hours.filter((n) => n && ok("08:00", hh(8 + n))).at(-1);
const open = hh(hours.find((h) => ok(hh(h), hh(h + 1)))), close = hh(hours.findLast((h) => ok(hh(h - 1), hh(h))));

let n = 0, bad = 0;
const same = (at, said, real) => { n++; if (said !== real) { bad++; console.log(`  不符 ${at}｜畫面寫「${said}」，系統是「${real}」`); } };
for (const f of fs.readdirSync(dir).filter((x) => /\.(html|js)$/.test(x)).sort()) for (const [line, s] of strings(path.join(dir, f))) {
  const at = `${f}:${line}`;
  for (const m of s.matchAll(/最長 ?(\d+) ?小時/g)) same(at, `最長 ${m[1]} 小時`, `最長 ${maxHours} 小時`);
  for (const m of s.matchAll(/開放 ?(\d\d:\d\d) ?[到–-] ?(\d\d:\d\d)/g)) same(at, `${m[1]} 到 ${m[2]}`, `${open} 到 ${close}`);
  for (const r of ROOMS) for (const m of s.matchAll(new RegExp(`${r.name}（(.+?)）`, "g"))) same(at, `${r.name}（${m[1]}）`, `${r.name}（${[`${r.capacity} 人`, r.equipment.join("、")].filter(Boolean).join("，")}）`);
}
console.log(`  核對 ${n} 處宣稱，不符 ${bad} 處`);
process.exitCode = bad ? 1 : 0;
