// 函式的參數，方向是反過來的。
import type { Booking } from "../shared/domain.ts";

type Slot = { start: string; end: string };
type OnBooking = (b: Booking) => void;

const logSlot = (s: Slot): void => console.log(s.start, s.end);
const f1: OnBooking = logSlot; // 要求比較少的函式，可以頂替要求比較多的

type Mine = Booking & { note: string };
const logNote = (b: Mine): void => console.log(b.note.length);
const f2: OnBooking = logNote; // 錯 TS2322

// 方法寫法的例外：同樣的內容，換一種標法就不檢查方向。
type StrictSink = { push: (b: Booking) => void };
type LooseSink = { push(b: Booking): void };
const strict: StrictSink = { push: logNote }; // 錯 TS2322
const loose: LooseSink = { push: logNote }; // 沒有錯誤

// 回傳值是正常方向；而且回傳 void 的函式型別，接受任何回傳值。
const log: (b: Booking) => void = (b) => b.id;
const ids: number[] = [];
[1, 2, 3].forEach((n) => ids.push(n)); // push 回傳長度，forEach 不在意
export { f1, f2, strict, loose, log };
