"use server";
import { all, remove, rename } from "./db.ts";

// 只有自己的預約旁邊才會出現「取消」，所以這裡沒有再檢查。← 這個想法就是漏洞
export async function cancelBooking(form: FormData): Promise<void> {
  remove(Number(form.get("id")));
}

export async function renameBooking(id: number, title: string) {
  rename(id, title);
  return { ok: true };
}

/** 維護用，沒有任何畫面呼叫它。 */
export async function clearRoom(form: FormData): Promise<void> {
  for (const b of all()) if (b.room === form.get("room")) remove(b.id);
}
