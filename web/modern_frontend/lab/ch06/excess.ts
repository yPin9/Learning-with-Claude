// 多餘屬性檢查：只針對「剛寫出來的物件字面值」。
import type { BookingDraft } from "../shared/domain.ts";

const send = (draft: BookingDraft): number => Object.keys(draft).length;

const base = { room: "tokyo", title: "週會", date: "2026-12-03", start: "09:00", end: "10:00" };
send({ ...base, bookedfor: "淑芬" }); // 錯 TS2561

const typo = { ...base, bookedfor: "淑芬" };
send(typo); // 同一個錯字，先存進變數就沒人管

// 全部欄位都是選填的型別，至少要對上一個，不然視為傳錯東西。
type Filter = { minCapacity?: number; equipment?: string };
const search = (f: Filter): Filter => f;
const wrong = { capacity: 6 };
search(wrong); // 錯 TS2559
const half = { minCapacity: 6, equipmnt: "投影機" };
search(half); // 對上一個就放行，錯字又溜過去了
