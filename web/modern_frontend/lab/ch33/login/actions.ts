"use server";
import { remove, rename } from "./db.ts";
import { currentUser, refuse } from "./session.ts";

// 只補了「有沒有登入」，還是少一道
export async function cancelBooking(form: FormData): Promise<void> {
  if (!currentUser()) { refuse(401, "E-4010"); return; }
  remove(Number(form.get("id")));
}

export async function renameBooking(id: number, title: string) {
  if (!currentUser()) return refuse(401, "E-4010");
  rename(id, title);
  return { ok: true as const };
}
