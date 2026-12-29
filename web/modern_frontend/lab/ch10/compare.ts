// 同一批資料交給四種寫法，結論要一致。最後弄壞一個，確認比對抓得到。
import { isDeepStrictEqual } from "node:util";
import { check, finish } from "../tools/check.ts";
import * as guard from "./by-guard.ts";
import * as mini from "./by-mini.ts";
import * as zodMini from "./by-zod-mini.ts";
import * as zod from "./by-zod.ts";

const good = { id: 1, room: "taipei", title: "週會", date: "2026-12-03", start: "10:00", end: "11:00", owner: "yijun", bookedFor: null, version: 1 };
const { version: _, ...noVersion } = good;
const SAMPLES: [string, unknown, boolean][] = [
  ["正常", good, true],
  ["多一個欄位 color", { ...good, color: "red" }, true],
  ["start 是 null", { ...good, start: null }, false],
  ["start 是 \"9:00\"", { ...good, start: "9:00" }, false],
  ["結束早於開始", { ...good, end: "09:00" }, false],
  ["少了 version", noVersion, false],
  ["bookedFor 是空字串", { ...good, bookedFor: "" }, true],
  ["id 是字串", { ...good, id: "1" }, false],
  ["整筆是 null", null, false],
  ["整筆是陣列", [good], false],
];
const WAYS = { 手寫: guard.parse, 迷你庫: mini.parse, "zod/mini": zodMini.parse, zod: zod.parse };

for (const [name, input, want] of SAMPLES) {
  const got = Object.entries(WAYS).map(([way, parse]) => [way, parse(input) !== null] as const);
  check(name, got.every(([, ok]) => ok === want), got.every(([, ok]) => ok === want) ? (want ? "四種都接受" : "四種都拒絕") : got.map(([w, ok]) => `${w}${ok ? "接受" : "拒絕"}`).join("、"));
}
const paths = (input: unknown): [string[], string[]] => {
  const a = mini.schema(input), b = zod.schema.safeParse(input);
  return [a.ok ? [] : a.issues.map((i) => i.path), b.success ? [] : b.error.issues.map((i) => i.path.join("."))];
};
const [a, b] = paths({ ...noVersion, start: null });
check("迷你庫與 zod 指出相同的位置", a.length > 0 && isDeepStrictEqual(a, b), a.join("、"));

const extra = SAMPLES[1]![1];
for (const [way, parse] of Object.entries(WAYS)) console.log(`      ${way}交出的資料${"color" in (parse(extra) ?? {}) ? "還帶著" : "沒有"} color`);

const careless = (v: unknown) => (typeof v === "object" && v !== null && "id" in v ? v : null); // 只看 id
const caught = SAMPLES.filter(([, input, want]) => (careless(input) !== null) !== want).length;
check("換成只看 id 的檢查，樣本抓得到", caught > 0, `${caught} 筆結論不同`);
finish();
