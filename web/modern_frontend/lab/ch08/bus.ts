// 型別安全的事件匯流排：事件名稱決定內容。
import type { Booking, LiveEvent } from "../shared/domain.ts";

export type Bus<E extends object> = {
  on: <K extends keyof E>(type: K, handler: (payload: E[K]) => void) => () => void;
  emit: <K extends keyof E>(type: K, payload: E[K]) => void;
};

export function createBus<E extends object>(): Bus<E> {
  const handlers: { [K in keyof E]?: Set<(payload: E[K]) => void> } = {};
  return {
    on: (type, handler) => {
      const set = (handlers[type] ??= new Set());
      set.add(handler);
      return () => { set.delete(handler); };
    },
    emit: (type, payload) => handlers[type]?.forEach((h) => h(payload)),
  };
}

// 排程板的事件：後端三種，加上畫面自己的一種。
type BoardEvents = Record<LiveEvent["type"], Booking> & { selected: { room: string; start: string } };
const bus = createBus<BoardEvents>();

const off = bus.on("deleted", (b) => console.log(`「${b.title}」取消了`));
bus.on("selected", (s) => console.log(`選了 ${s.room} ${s.start}`));

const booking: Booking = { id: 1, room: "tokyo", title: "專案週報", date: "2026-12-02", start: "15:00", end: "17:00", owner: "azhe", bookedFor: null, version: 3 };
bus.emit("deleted", booking);
bus.emit("selected", { room: "seoul", start: "09:00" });
off();
bus.emit("deleted", booking); // 已經取消訂閱，不會印

bus.emit("selected", booking); // 沒有錯誤：Booking 也有 room 和 start，形狀符合（Ch 6）
bus.emit("deleted", { room: "seoul", start: "09:00" }); // 錯 TS2740
bus.on("delete", () => {}); // 錯 TS2345
bus.on("selected", (s) => s.title); // 錯 TS2339
