// 一個動作該自動到什麼程度？輸入三個問題的答案，輸出四種做法之一。規則是本課作者的判斷，不是業界標準。
import { pathToFileURL } from "node:url";

const LEVELS = ["不做", "只給建議，人自己做", "提案，人確認才做", "先做，馬上告知並可復原"];
// harm：錯了的代價（低＝自己改一下、中＝影響別人、高＝錢、法律、安全）
// undo：傷害發生之前救得回來嗎　seen：錯了，使用者當場看得出來嗎　allowed：這個人本來就有權做嗎
export function decide({ harm, undo, seen, allowed = true }) {
  if (!allowed) return [LEVELS[0], "使用者自己都不能做的事，AI 也不能代做"];
  if (harm === "高" && !undo) return [LEVELS[1], "代價高又救不回來"];
  if (!undo) return [LEVELS[2], "救不回來，要先看過"];
  if (harm !== "低") return [LEVELS[2], "會影響別人"];
  if (!seen) return [LEVELS[2], "錯了不會被發現，復原鈕沒有人會按"];
  return [LEVELS[3], "代價低、看得到、救得回來"];
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const cases = [
    ["把句子拆成日期、時間，填進表單", { harm: "低", undo: true, seen: true }],
    ["照「你平常都訂 Taipei」預先選好會議室", { harm: "低", undo: true, seen: true }],
    ["沒說多久，自己補成一小時", { harm: "低", undo: true, seen: false }],
    ["建立一筆預約", { harm: "中", undo: true, seen: false }],
    ["建立預約，並寄邀請給公司外的客戶", { harm: "中", undo: false, seen: false }],
    ["替公司升級方案，因為這間要視訊", { harm: "高", undo: false, seen: false }],
    ["請同事的會議讓出時段（取消別人的預約）", { harm: "中", undo: false, seen: false, allowed: false }],
  ];
  for (const [what, q] of cases) { const [level, why] = decide(q); console.log(`${what}\n  代價${q.harm}・${q.undo ? "可復原" : "不可復原"}・${q.seen ? "看得出錯" : "看不出錯"} → ${level}（${why}）`); }
}
