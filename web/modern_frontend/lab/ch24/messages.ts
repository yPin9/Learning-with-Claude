import { check, finish } from "../tools/check.ts";
import { formatter } from "./src/message.ts";
import ar from "./src/messages/ar.ts";
import de from "./src/messages/de.ts";
import en from "./src/messages/en.ts";
import zh from "./src/messages/zh-TW.ts";

const all = { "zh-TW": zh, en, de, ar }, counts = [0, 1, 2, 5, 21, 1200];
for (const [locale, messages] of Object.entries(all)) console.log(`${locale.padEnd(6)} ${counts.map((n) => formatter(locale, messages)("count", { n })).join(" | ")}`);
console.log(formatter("zh-TW", zh)("taken", { room: "東京", start: "14:00" }));
console.log(formatter("en", en)("taken", { room: "Tokyo", start: "14:00" }));

const e = formatter("en", en);
check("英文的 0、1、2 是三種寫法", [0, 1, 2].map((n) => e("count", { n })).join() === "No bookings today,1 booking today,2 bookings today");
check("阿拉伯文的 1、2、5、21 是四種寫法", new Set([1, 2, 5, 21].map((n) => formatter("ar", ar)("count", { n }).replace(/[\d٠-٩]+/g, "#"))).size === 4);

const throws = (f: () => unknown) => { try { f(); return ""; } catch (x) { return (x as Error).message; } }; // 這支檔案只丟 Error
const noOther = throws(() => formatter("en", { a: "{n, plural, one {x}}" })("a", { n: 1 })), missing = throws(() => e("taken", { room: "Tokyo" }));
console.log(`${noOther}\n${missing}`);
check("寫錯或漏給變數，當場知道", noOther.includes("other") && missing === "沒有給 start");
const keys = (m: object) => Object.keys(m).sort().join();
const vars = (s: string) => [...new Set([...s.matchAll(/\{(\w+)(?=[,}])/g)].map((m) => m[1]))].sort().join();
check("每個語言的鍵值與變數都一樣", Object.values(all).every((m) => keys(m) === keys(zh) && Object.entries(m).every(([k, s]) => vars(s) === vars(zh[k as keyof typeof zh])))); // 前半已確認鍵值相同
finish();
