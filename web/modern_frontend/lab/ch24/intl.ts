// 瀏覽器內建的 Intl 會什麼。
import { check, finish } from "../tools/check.ts";

const at = new Date("2026-12-02T06:00:00Z"), timeZone = "Asia/Taipei";
const plain = (s: string) => s.replace(/[\u202f\u00a0]/g, "␣").replace(/[\u200e\u200f\u061c]/g, ""); // 看不見的空白畫出來，方向標記拿掉
for (const l of ["zh-TW", "en-US", "de-DE", "ar-EG"]) console.log([
  l,
  new Intl.DateTimeFormat(l, { dateStyle: "medium", timeStyle: "short", timeZone }).format(at),
  new Intl.NumberFormat(l).format(1234567.5),
  new Intl.ListFormat(l).format(["A", "B", "C"]),
].map(plain).join("  |  "));

console.log("\n數量    " + [0, 1, 2, 5, 21].map((n) => String(n).padEnd(6)).join(""));
const cats = (l: string) => [0, 1, 2, 5, 21].map((n) => new Intl.PluralRules(l).select(n));
for (const l of ["zh-TW", "en", "ru", "ar"]) console.log(l.padEnd(8) + cats(l).map((c) => c.padEnd(6)).join(""));
check("同一個 21：英文 other，俄文 one，阿拉伯文 many", ["en", "ru", "ar"].map((l) => cats(l)[4]).join() === "other,one,many");

const rooms = ["大會議室", "三樓討論室", "小會議室", "一樓接待室"], sort = (l: string) => rooms.toSorted(new Intl.Collator(l).compare).join("、");
console.log(`\n直接 sort()     ${rooms.toSorted().join("、")}\nzh-TW 筆畫      ${sort("zh-TW")}\nzh-TW 注音      ${sort("zh-TW-u-co-zhuyin")}\nzh-CN 拼音      ${sort("zh-CN")}`);
const floors = ["Room 10", "Room 9"], numeric = floors.toSorted(new Intl.Collator("en", { numeric: true }).compare);
console.log(`${floors.toSorted().join("、")}  →  numeric: true  →  ${numeric.join("、")}`);
check("同一份清單，三種中文排序都不同", new Set(["zh-TW", "zh-TW-u-co-zhuyin", "zh-CN"].map(sort)).size === 3);

const title = "親子日👨‍👩‍👧場勘", seg = [...new Intl.Segmenter("zh-TW").segment(title)].map((s) => s.segment);
console.log(`\n「${title}」 length ${title.length}，展開 ${[...title].length}，看起來 ${seg.length} 個字`);
console.log(`前四個字：slice 得到「${title.slice(0, 4).toWellFormed()}」，Segmenter 得到「${seg.slice(0, 4).join("")}」`);
console.log(`斷詞：${[...new Intl.Segmenter("zh-TW", { granularity: "word" }).segment("週四下午討論專案週報")].map((s) => s.segment).join(" / ")}`);
check("slice 切壞表情符號，Segmenter 不會", !title.slice(0, 4).isWellFormed() && seg.length === 6 && seg[3] === "👨‍👩‍👧");
check("全形輸入轉半形後才搜得到", !"ＴＯＫＹＯ".toLowerCase().includes("tokyo") && "ＴＯＫＹＯ".normalize("NFKC").toLowerCase().includes("tokyo"));
finish();
