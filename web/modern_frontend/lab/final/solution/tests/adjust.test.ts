// 規則用單元測試守：瀏覽器裡一次只能試一種，這裡一次試完邊界。
import { afterEach, expect, test, vi } from "vitest";
import { save, shift } from "@app/adjust.ts";
import type { Booking } from "../shared/domain.ts";

const base: Booking = { id: 6, room: "taipei", title: "供應商來訪", date: "2026-12-02", start: "16:30", end: "18:00", owner: "yijun", bookedFor: "淑芬", version: 1 };
afterEach(() => { vi.unstubAllGlobals(); });
/** 依序回答每一次請求，並記下送出的版本。 */
function answers(...list: (Response | Error)[]) {
  const versions: string[] = [];
  vi.stubGlobal("fetch", async (_: string, init: RequestInit) => {
    versions.push(new Headers(init.headers).get("if-match") ?? "");
    const a = list.shift();
    if (!a || a instanceof Error) throw a ?? new Error("多送了一次");
    return a;
  });
  return versions;
}
const stale = (current: Booking) => Response.json({ code: "E-4120", current }, { status: 412 });
const mine = { room: "seoul", start: "17:00", end: "18:30" };

test.each([
  ["往後兩格", 2, "17:30", "19:00"], ["往前兩格", -2, "15:30", "17:00"],
  ["貼著打烊", 99, "18:30", "20:00"], ["貼著開門", -99, "08:00", "09:30"],
])("拖曳：%s，長度不變", (_, slots, start, end) => {
  expect(shift(base, "seoul", slots)).toEqual({ room: "seoul", start, end });
});
test("上次其實改到了，再存一次當成功", async () => {
  answers(stale({ ...base, ...mine, version: 2 }));
  expect(await save(base, mine)).toMatchObject({ is: "saved", booking: { version: 2 } });
});
test("對方只改主旨：用新的版本再送，不打擾使用者", async () => {
  const theirs = { ...base, title: "供應商簽約", version: 2 }, versions = answers(stale(theirs), Response.json({ ...theirs, ...mine, version: 3 }));
  expect(await save(base, mine)).toMatchObject({ is: "saved", booking: { title: "供應商簽約" } });
  expect(versions).toEqual(["1", "2"]);
});
test("對方移走了：要問，不能自己蓋過去", async () => {
  answers(stale({ ...base, room: "tokyo", version: 2 }));
  expect(await save(base, mine)).toMatchObject({ is: "clash", theirs: { room: "tokyo" } });
});
test.each([["斷線", new TypeError("Failed to fetch")], ["閘道的 HTML", new Response("<h1>502</h1>", { status: 502 })], ["500", Response.json({ code: "E-5000" }, { status: 500 })]])("%s：不知道有沒有改到", async (_, answer) => {
  answers(answer);
  expect(await save(base, mine)).toEqual({ is: "unsure" });
});
