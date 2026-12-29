// 組出完整合格版。用法：node practice-e/build_v2.mjs 目的目錄
// 手動合併的只有 v2/rooms.js；其餘從各章複製，所以那些章節的檔案改了，這裡會跟著變。
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const LAB = path.join(import.meta.dirname, "..");
const read = (f) => fs.readFileSync(path.join(LAB, f), "utf8");
const main = (html) => html.match(/<main>[\s\S]*<\/main>/)[0];

export function build(to) {
  fs.cpSync(path.join(LAB, "practice-b/solution/public"), to, { recursive: true }); // 含 ch12～14
  const put = (f, text) => fs.writeFileSync(path.join(to, f), text);
  put("rooms.html", read("ch32/public/rooms.html")); // label、說明、狀態訊息的位置
  put("rooms.js", read("practice-e/v2/rooms.js"));
  // ch20 的方案頁還是舊導覽，只取 <main>，標題換回使用者的詞
  const old = read("practice-b/solution/public/upgrade.html");
  put("upgrade.html", old.replace(main(old), () => main(read("ch20/public/upgrade.html")).replace("方案維護", "方案與帳單")));
  put("style.css", read("practice-b/solution/public/style.css") + `
/* 會議室頁：ch30 的留位置＋ch32 的窄畫面。行高跟著 ch14 改成 1.6 */
.card img { max-width: 100%; height: auto; }
#notice { min-height: calc(1.6em + 48px); }
@media (max-width: 340px) { #notice { min-height: calc(3.2em + 48px); } }
#count { min-height: 1.6em; } /* 狀態訊息晚半秒才出現，先留一行 */
`);
  return to;
}

if (process.argv[1] && import.meta.url === pathToFileURL(fs.realpathSync(process.argv[1])).href) {
  const to = process.argv[2];
  if (!to || fs.existsSync(to)) { console.error("用法：node practice-e/build_v2.mjs 目的目錄（要是還不存在的目錄）"); process.exit(2); }
  build(to);
  console.log(`組好了：${fs.readdirSync(to).length} 個項目`);
}
