// 型別檢查全部通過，執行時每一段都會炸。
import type { Booking, Room } from "../shared/domain.ts";

let survived = 0;
const attempt = (name: string, run: () => unknown): void => {
  try { console.log(`${name}：沒有炸，得到 ${String(run())}`); survived++; } catch (e) { console.log(`${name}：${(e as Error).message}`); }
};

attempt("陣列可變又共變", () => {
  const rooms: Room[] = [];
  const named: { name: string }[] = rooms; // Room[] 當成「有名字的東西」的陣列
  named.push({ name: "走廊" }); // 對 named 來說合法
  return rooms[0]?.capacity.toFixed(0); // 對 rooms 來說，capacity 一定是數字
});

attempt("方法參數雙向", () => {
  const sink: { push(b: Pick<Booking, "id">): void } = { push: (b: Booking) => console.log(b.title.trim()) };
  sink.push({ id: 1 });
});

attempt("any 會傳染", () => {
  const body = JSON.parse('{"start":null}'); // any
  const b: Pick<Booking, "start"> = body;
  return b.start.split(":");
});

attempt("斷言說了算", () => {
  const b = {} as Booking;
  return b.title.trim();
});
if (survived) process.exitCode = 1; // 有一段沒炸，代表這個範例失效了
