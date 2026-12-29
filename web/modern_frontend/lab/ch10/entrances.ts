// 資料從哪些門進來？把滑鼠移上去，看編譯器在每一道門口知道多少。
/// <reference types="vite/client" />
import type { Booking, Room } from "../shared/domain.ts";

export async function network(): Promise<void> {
  const body = await (await fetch("/api/rooms")).json();
  //    ^?
  const rooms: Room[] = body; // 沒有錯誤：any 可以當成任何東西
  void rooms;
}
export function browser(): void {
  const saved = localStorage.getItem("draft");
  //    ^?
  const draft = JSON.parse(saved ?? "{}");
  //    ^?
  const date = new URLSearchParams(location.search).get("date");
  //    ^?
  addEventListener("message", (e) => {
    const message = e.data;
    //    ^?
    void message;
  });
  void [draft, date];
}
export function config(): void {
  const port = process.env.PORT;
  //    ^?
  const base = import.meta.env.VITE_API_BASE;
  //    ^?
  void [port, base];
}
export function failure(): void {
  try { JSON.parse("<html>"); } catch (e) {
    //                                 ^?
    void e.message; // 錯 TS18046
  }
}
// 有型別的假象：這三行都編得過，沒有一行檢查過資料。
export const asserted = JSON.parse('[{"id":7}]') as Booking[];
export const annotated: Booking[] = JSON.parse('[{"id":7}]');
export const looks = asserted[0]?.start.length; // 執行時會壞：start 不存在
