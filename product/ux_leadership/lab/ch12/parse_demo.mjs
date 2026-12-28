// 使用者會怎麼寫？每一列是一種寫法與我們的處理。預期值寫死，跑錯就失敗。
import { parseDate, parseTime, describeDate } from "./public/parse.js";
const NOW = "2026-12-02T14:05"; // 週三
const dates = [
  ["2026/12/07", "2026-12-07"], ["2026-12-07", "2026-12-07"], ["12/7", "2026-12-07"], ["１２／７", "2026-12-07"], ["12月7日", "2026-12-07"],
  ["20261207", "2026-12-07"], ["115/12/7", "2026-12-07"], ["明天", "2026-12-03"], ["1/5", "2027-01-05"],
  ["2/30", "no-such-day"], ["07/12/2026", "format"], ["26/12/7", "format"], ["下週一", "format"],
];
const times = [["10:00", "10:00"], ["１０：００", "10:00"], ["1000", "10:00"], ["10點半", "10:30"], ["下午 2 點", "14:00"], ["2:30pm", "14:30"], ["2", "02:00"], ["25:00", "format"], ["中午過後", "format"]];
const wide = (s) => [...s].reduce((n, c) => n + (c > "\u2e7f" ? 2 : 1), 0); // 中文與全形字占兩格
let bad = 0;
const show = (rows, fn, tell) => { for (const [text, want] of rows) {
  const r = fn(text), got = r.value ?? r.error;
  if (got !== want) bad++;
  console.log(`  ${r.value ? "收" : "問"}  ${text + " ".repeat(Math.max(1, 14 - wide(text)))} → ${r.value ? tell(r.value) : got}${got === want ? "" : `（預期 ${want}）`}`);
} };
console.log("日期（今天是 2026-12-02，週三）"); show(dates, (t) => parseDate(t, NOW), (v) => `${v}　${describeDate(v).split("，")[1]}`);
console.log("時間"); show(times, parseTime, (v) => v);
console.log(`${dates.length + times.length} 種寫法，和預期不同 ${bad} 種`);
process.exitCode = bad ? 1 : 0;
