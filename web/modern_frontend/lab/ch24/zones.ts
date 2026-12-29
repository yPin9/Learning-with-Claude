// 四個時區的人看同一筆資料。
import { check, finish } from "../tools/check.ts";
import { formatDate as v1 } from "../app/src/format.ts";
import { formatDate as fixed } from "./app/src/format.ts";

const ZONES = ["Asia/Taipei", "Europe/Berlin", "America/Los_Angeles", "Pacific/Auckland"];
const meeting = { date: "2026-12-02", start: "14:00", zone: "Asia/Taipei" }; // 會議室在台北
const instant = Temporal.PlainDateTime.from(`${meeting.date}T${meeting.start}`).toZonedDateTime(meeting.zone);
const old: string[] = [], now: string[] = [], local: string[] = [];

for (const zone of ZONES) {
  process.env.TZ = zone; // Node 會立刻改用這個時區，等於換一台電腦
  old.push(v1(meeting.date));
  now.push(fixed(meeting.date));
  local.push(instant.withTimeZone(zone).toLocaleString("zh-TW", { month: "long", day: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }));
  console.log(`${zone.padEnd(20)} v1「${old.at(-1)}」 修正後「${now.at(-1)}」 會議開始時，當地是 ${local.at(-1)}`);
}
check("v1 只有洛杉磯少一天", old.join() === "12月2日週三,12月2日週三,12月1日週二,12月2日週三");
check("修正後四個時區看到同一天", new Set(now).size === 1 && now[0] === "12月2日週三");
check("同一個瞬間，四個當地時刻", new Set(local).size === 4);

// 日光節約：洛杉磯 2027-03-14 凌晨兩點直接跳到三點，那一天只有 23 小時。
const LA = "America/Los_Angeles", before = Temporal.ZonedDateTime.from(`2027-03-13T10:00[${LA}]`);
const show = (z: Temporal.ZonedDateTime) => z.toPlainDateTime().toString({ smallestUnit: "minute" }).replace("T", " ");
const plus24 = show(before.add({ hours: 24 })), plusDay = show(before.add({ days: 1 }));
console.log(`\n洛杉磯 ${show(before)} 的會議，隔天同一時間：加 24 小時 → ${plus24}，加一天 → ${plusDay}（那天有 ${before.add({ days: 1 }).hoursInDay} 小時）`);
check("加 24 小時差了一小時，加一天才是 10:00", plus24 === "2027-03-14 11:00" && plusDay === "2027-03-14 10:00");

const tries = ["2027-03-14T02:30", "2026-11-01T01:30"].map((t) => {
  const at = (disambiguation: "earlier" | "later") => Temporal.PlainDateTime.from(t).toZonedDateTime(LA, { disambiguation });
  const same = at("earlier").toPlainDateTime().equals(t), text = same ? `出現兩次（${at("earlier").offset} 與 ${at("later").offset}）` : "不存在";
  console.log(`洛杉磯的 ${t.replace("T", " ")}：${text}`);
  return text;
});
check("有些時刻不存在，有些出現兩次", tries[0] === "不存在" && tries[1]!.startsWith("出現兩次"));

const bad = "2027-02-30", viaDate = new Date(Date.UTC(2027, 1, 30)).toISOString().slice(0, 10);
let viaTemporal = "收下了";
try { Temporal.PlainDate.from(bad); } catch (e) { viaTemporal = (e as Error).name; } // 規格規定丟的是 RangeError
console.log(`\n${bad}：Date.UTC 默默變成 ${viaDate}，Temporal.PlainDate 丟出 ${viaTemporal}`);
check("不存在的日期會被 Temporal 擋下", viaDate === "2027-03-02" && viaTemporal === "RangeError");
finish();
