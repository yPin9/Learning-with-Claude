// 練習讀長訊息：錯在很裡面。
import type { Booking, LiveEvent } from "../shared/domain.ts";

type Handlers = { onChange: (e: LiveEvent) => void; onLoad: (list: { day: string; items: Booking[] }) => void };
const saved = { day: "2026-12-02", items: [{ id: 1, room: "tokyo", title: "專案週報", date: "2026-12-02", start: 900, end: "10:00", owner: "yijun", bookedFor: null, version: 1 }] };
declare const handlers: Handlers;
handlers.onLoad(saved); // 錯 TS2345
