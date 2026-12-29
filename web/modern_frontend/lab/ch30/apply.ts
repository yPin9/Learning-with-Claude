// 收到事件時：直接套用到手上的清單，會遇到哪些順序問題。純函式，不需要瀏覽器。
import type { Booking, LiveEvent } from "../shared/domain.ts";
import { check, finish } from "../tools/check.ts";

const row = (version: number, start = "16:00"): Booking => ({ id: 1000, room: "seoul", title: "面談", date: "2026-12-02", start, end: "17:00", owner: "yijun", bookedFor: null, version });
type Apply = (rows: Booking[], e: LiveEvent) => Booking[];

const naive: Apply = (rows, { type, booking }) =>
  type === "created" ? [...rows, booking] : type === "deleted" ? rows.filter((b) => b.id !== booking.id) : rows.map((b) => (b.id === booking.id ? booking : b));

/** 用 id 認、用 version 比新舊；刪掉的要記住，晚到的更新才不會讓它復活。 */
function careful(): Apply {
  const gone = new Set<number>();
  return (rows, { type, booking }) => {
    if (type === "deleted") { gone.add(booking.id); return rows.filter((b) => b.id !== booking.id); }
    if (gone.has(booking.id)) return rows;
    const old = rows.find((b) => b.id === booking.id);
    if (old && old.version >= booking.version) return rows;
    return [...rows.filter((b) => b.id !== booking.id), booking];
  };
}
const CASES: [string, Booking[], LiveEvent[], string][] = [
  ["自己訂的，回應和事件各來一次", [row(1)], [{ type: "created", booking: row(1) }], "16:00"],
  ["兩次修改，後改的先到", [row(1)], [{ type: "updated", booking: row(3, "18:00") }, { type: "updated", booking: row(2, "17:00") }], "18:00"],
  ["已經取消，建立的通知才到", [], [{ type: "deleted", booking: row(1) }, { type: "created", booking: row(1) }], "沒有"],
  ["斷線時漏掉一次取消", [row(1)], [], "沒有"],
];
const show = (rows: Booking[]) => rows.map((b) => b.start).join("、") || "沒有";
const wrong = { naive: 0, careful: 0 };
for (const [name, start, events, right] of CASES) {
  const a = show(events.reduce(naive, start)), b = show(events.reduce(careful(), start));
  if (a !== right) wrong.naive++;
  if (b !== right) wrong.careful++;
  console.log(`${name}：正確是 ${right}；照著套 ${a}；認 id 與版本 ${b}`);
}
check("照著套四種都錯，認 id 與版本只剩漏掉的救不了", wrong.naive === 4 && wrong.careful === 1);
finish();
