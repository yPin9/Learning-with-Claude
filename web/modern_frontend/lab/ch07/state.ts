// 同一件事，改成可辨識聯集：每種狀態帶著它自己需要的資料，別的寫不進去。
import type { Booking } from "../shared/domain.ts";

export type BoardState =
  | { status: "loading" }
  | { status: "ready"; bookings: Booking[] }
  | { status: "refreshing"; bookings: Booking[] } // 手上是舊資料，新的在路上
  | { status: "failed"; code: string };

export function assertNever(x: never): never {
  throw new Error(`沒有處理的狀態：${JSON.stringify(x)}`);
}

// 寫法一：switch 加 assertNever
export function draw(s: BoardState): string {
  switch (s.status) {
    case "loading": return "轉圈圈";
    case "ready": return `格子（${s.bookings.length} 筆）`;
    case "refreshing": return `更新中＋格子（${s.bookings.length} 筆）`;
    case "failed": return `載入失敗（${s.code}）`;
    default: return assertNever(s);
  }
}

// 寫法二：switch 沒有 default，靠回傳型別標註
export function bookingsOf(s: BoardState): Booking[] {
  switch (s.status) {
    case "ready":
    case "refreshing": return s.bookings;
    case "loading":
    case "failed": return [];
  }
}

// 寫法三：對照表
export const ANNOUNCE: Record<BoardState["status"], string> = {
  loading: "讀取中",
  ready: "讀取完成",
  refreshing: "正在更新",
  failed: "讀取失敗",
};

// 寫法四：只問自己關心的那一種，其他全部歸到 else
export function canBook(s: BoardState): boolean {
  if (s.status === "loading" || s.status === "failed") return false;
  return true;
}

// 不可能的組合，寫不出來。
const both: BoardState = { status: "failed", code: "E-5000", bookings: [] }; // 錯 TS2353
const none: BoardState = { status: "ready" }; // 錯 TS2322
void both; void none;

if (import.meta.main) {
  const flow: BoardState[] = [{ status: "loading" }, { status: "failed", code: "E-5000" }, { status: "loading" }, { status: "ready", bookings: [] }];
  for (const s of flow) console.log(`${s.status} → ${draw(s)}`);
}
