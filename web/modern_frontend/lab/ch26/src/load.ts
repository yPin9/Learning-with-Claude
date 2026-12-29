import type { Booking } from "../../shared/domain.ts";

export async function load(date: string, signal?: AbortSignal): Promise<Booking[]> {
  const res = await fetch(`/api/bookings?date=${date}`, { signal: signal ?? null });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return (await res.json()) as Booking[]; // 實驗頁，後端是自己的；正式程式要檢查（Ch 10）
}
export async function remove(id: number): Promise<void> {
  const res = await fetch(`/api/bookings/${id}`, { method: "DELETE" });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
}
