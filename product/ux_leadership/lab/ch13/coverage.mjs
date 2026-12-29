// 錯誤合約的覆蓋率：後端每一種錯誤，畫面都有專屬的句子嗎？
// 清單直接從 app/server.mjs 讀出來，後端加了新規則，這支腳本就會變紅。用法：node ch13/coverage.mjs [public 目錄 ...]
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const src = fs.readFileSync("app/server.mjs", "utf8");
const errors = [];
for (const [, field, rule] of src.matchAll(/bad\((f|"\w+"), "(\w+)"\)/g))
  for (const f of field === "f" ? ["start", "end"] : [field.replaceAll('"', "")]) errors.push({ code: "E-4012", field: f, rule });
for (const [, code] of src.matchAll(/code: "(E-\d+)"/g)) if (code !== "E-4012" && !errors.some((e) => e.code === code)) errors.push({ code });
errors.find((e) => e.code === "E-4090").conflict = { start: "10:00", end: "11:00" };

async function speaker(dir) { // 三個版本的訊息介面不同，統一成 body → [句子, 是專屬的嗎]
  const file = path.resolve(dir, "messages.js");
  if (!fs.existsSync(file)) return (b) => [`${b.code} 作業失敗`, false];
  const m = await import(pathToFileURL(file));
  if (m.lookup) return (b) => { const r = m.lookup(b); return [r.what + r.fix, r.known && Boolean(r.what && r.fix)]; };
  const fallback = m.fieldMessage("?", "?");
  return (b) => { const s = b.conflict ? m.conflictMessage(b.conflict) : b.field ? m.fieldMessage(b.field, b.rule) : "（沒有對應）"; return [s, Boolean(b.conflict) || (b.field && s !== fallback)]; };
}

const dirs = process.argv.slice(2);
let last = 0;
for (const dir of dirs) {
  const say = await speaker(dir);
  const miss = errors.filter((e) => !say(e)[1]);
  last = miss.length;
  console.log(`${dir}：後端 ${errors.length} 種錯誤，有專屬句子 ${errors.length - miss.length} 種`);
  if (miss.length < errors.length) for (const e of miss) console.log(`  缺 ${e.field ? `${e.field}.${e.rule}` : e.code}　目前會說：${say(e)[0]}`);
}
process.exitCode = last ? 1 : 0;
