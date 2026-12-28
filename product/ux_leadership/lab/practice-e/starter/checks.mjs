// 起點：九類檢查只寫好一類（words）。複製到 practice-e/mine/ 之後，把其餘八類補上。
// 約定：每一類是 async (ctx) => ({ seen, findings, unstable })
//   seen      實際看了幾個東西（頁面、狀態、段落）。沒看到任何東西要回傳 0，不要回傳「沒問題」
//   findings  [{ rule, at, note }]。rule 用「類別/規則」，at 是穩定的位置：不要放行號，也不要放量到的數字
//   unstable  重跑之後才過的項目，一句話一個字串
import fs from "node:fs";
import path from "node:path";
import { execFile } from "node:child_process";
import { strings, check as badWords } from "../../ch13/lint_words.mjs";

const LAB = path.join(import.meta.dirname, "../..");

// 不能匯入的腳本用子程序跑。結束碼 1 的意思可能是「找到問題」，也可能是「腳本當掉」，想一下怎麼分
export function tool(script, args) {
  return new Promise((ok) => execFile("node", [script, ...args], { cwd: LAB, timeout: 60_000 }, (e, out, err) => ok({ code: e ? e.code : 0, out, err })));
}

export async function words(ctx) {
  const files = fs.readdirSync(ctx.dir).filter((f) => /\.(html|js)$/.test(f)).sort();
  const all = files.flatMap((f) => strings(path.join(ctx.dir, f)).map(([, s]) => [f, s]));
  const findings = all.flatMap(([f, s]) => badWords(s).map(([w, use]) => ({ rule: "words/term", at: `${f} 「${w}」`, note: `「${s.slice(0, 24)}」→ ${use}` })));
  // TODO：ch13/coverage.mjs，後端 13 種錯誤都要有專屬句子
  return { seen: all.length, findings, unstable: [] };
}

// TODO：page、axe、control、walk、flow、vitals、dark、facts
export const CHECKS = { words };
