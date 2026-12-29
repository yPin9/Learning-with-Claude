// 表單規則是純函式，不用瀏覽器也不用 React，直接在 Node 裡檢查。
import { check, finish } from "../tools/check.ts";
import { empty, reduce, type Action, type Form } from "./src/rules.ts";

const run = (...actions: Action[]): Form => actions.reduce(reduce, empty);
const pick: Action = { type: "picked", room: "seoul", start: "16:00" };
const show = (f: Form) => `${f.room} ${f.start}–${f.end}「${f.title}」${f.status.is}`;

const picked = run(pick);
check("選時段會帶進三個欄位", show(picked) === "seoul 16:00–17:00「」editing", show(picked));
const long = run(pick, { type: "typed", field: "end", value: "18:00" }, { type: "typed", field: "start", value: "14:30" });
check("改開始時間，長度不變", long.end === "16:30", show(long));
const again = run(pick, { type: "typed", field: "title", value: "面談" }, { type: "submitted" }, { type: "succeeded" }, { ...pick, start: "17:00" });
check("訂好之後選別的時段，不再說訂好了", again.status.is === "editing", show(again));
const during = run(pick, { type: "submitted" }, { ...pick, start: "17:00" }, { type: "failed", code: "E-4090" });
check("送出中改不了內容，失敗後內容還在", during.start === "16:00" && during.status.is === "failed", show(during));
finish();
