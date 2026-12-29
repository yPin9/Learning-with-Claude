// 動手練習的參考解答：oneOf 與草稿讀取，附測試。
import type { Equal, Expect } from "../ch08/equal.ts";
import type { LiveEvent } from "../shared/domain.ts";
import { check, finish } from "../tools/check.ts";
import { object, string, type Infer, type Schema } from "./app/src/schema.ts";
import { schema as booking } from "./by-mini.ts";

export const oneOf = <const T extends string>(...allowed: T[]): Schema<T> => (v, path = "") => {
  const hit = allowed.find((a) => a === v);
  return hit === undefined ? { ok: false, issues: [{ path, message: `要 ${allowed.join("、")} 其中之一` }] } : { ok: true, data: hit };
};
const liveEvent = object({ type: oneOf("created", "updated", "deleted"), booking });
export type Test = Expect<Equal<Infer<typeof liveEvent>, LiveEvent>>;

const draft = object({ room: string, title: string });
type Draft = Infer<typeof draft>;
export function readDraft(text: string | null): Draft | null {
  if (text === null) return null;
  try {
    const r = draft(JSON.parse(text));
    return r.ok ? r.data : null;
  } catch { return null; } // 不是 JSON，和格式不對一樣處理：當作沒有草稿
}
if (import.meta.main) {
  const good = { id: 1, room: "taipei", title: "週會", date: "2026-12-03", start: "10:00", end: "11:00", owner: "yijun", bookedFor: null, version: 1 };
  check("認得的事件", liveEvent({ type: "updated", booking: good }).ok);
  const moved = liveEvent({ type: "moved", booking: good });
  check("不認得的事件", !moved.ok, moved.ok ? "" : `${moved.issues[0]?.path} ${moved.issues[0]?.message}`);
  check("正常的草稿", readDraft('{"room":"tokyo","title":"面談"}')?.room === "tokyo");
  check("沒有、不是 JSON、舊格式都當成沒有草稿", [null, "{oops", '{"roomId":"tokyo"}', "null"].every((t) => readDraft(t) === null));
  finish();
}
