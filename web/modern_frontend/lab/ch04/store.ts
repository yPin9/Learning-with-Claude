// 一個 15 行的 store：值「變了」才通知訂閱者。變了沒有，用 Object.is 判斷。
import type { Booking } from "../shared/domain.ts";

function createStore<T>(initial: T) {
  let value = initial;
  const listeners = new Set<() => void>();
  return {
    get: () => value,
    set(next: T) {
      if (Object.is(value, next)) return; // 同一個參考，視為沒變
      value = next;
      for (const f of listeners) f();
    },
    subscribe(f: () => void) { listeners.add(f); return () => listeners.delete(f); },
  };
}

const row = (id: number, title: string, start: string): Booking =>
  ({ id, room: "tokyo", title, date: "2026-12-02", start, end: "18:00", owner: "yijun", bookedFor: null, version: 1 });
const start = () => createStore([row(5, "專案週報", "15:00"), row(6, "供應商來訪", "16:30"), row(7, "面談", "17:00")]);
const same = (a: Booking[], b: Booking[]) => b.map((x) => (a.includes(x) ? "沿用" : "新的")).join("、");

// 一：就地修改
{
  const store = start();
  let calls = 0;
  store.subscribe(() => calls++);
  const list = store.get();
  list.push(row(8, "午茶", "17:30"));
  store.set(list);
  console.log(`就地 push：資料有 ${store.get().length} 筆，通知 ${calls} 次`);
}
// 二：不可變更新
{
  const store = start(), before = store.get();
  let calls = 0;
  store.subscribe(() => calls++);
  store.set(before.map((b) => (b.id === 6 ? { ...b, start: "17:00" } : b)));
  console.log(`map＋展開：通知 ${calls} 次，三筆依序是 ${same(before, store.get())}，舊資料仍是 ${before[1]?.start}`);
}
// 三：整份深複製
{
  const store = start(), before = store.get();
  const copy = structuredClone(before);
  if (copy[1]) copy[1].start = "17:00";
  store.set(copy);
  console.log(`structuredClone：三筆依序是 ${same(before, store.get())}`);
}
// 四：展開只複製一層
{
  const room = { name: "Tokyo", equipment: ["視訊設備", "白板"] };
  const copy = { ...room, name: "Tokyo（整修中）" };
  copy.equipment.push("投影機");
  console.log(`改了複本的設備，原本的變成：${room.name} ${room.equipment.join("、")}`);
}
