"use server";
import { find, remove, rename } from "./db.ts";
import { currentUser, refuse } from "./session.ts";
import type { Booking } from "../shared/domain.ts";
import type { Refused } from "./session.ts";

/** 三道門：誰（401）、東西存不存在（404）、是不是你的（403，規則 R4）。每個會改資料的函式都從這裡開始。 */
function mine(id: unknown): Booking | Refused {
  const me = currentUser();
  if (!me) return refuse(401, "E-4010");
  const row = typeof id === "number" && Number.isSafeInteger(id) ? find(id) : undefined;
  if (!row) return refuse(404, "E-4040");
  return row.owner === me.id ? row : refuse(403, "E-4030");
}

export async function cancelBooking(form: FormData): Promise<void> {
  const row = mine(Number(form.get("id")));
  if ("ok" in row) return;
  remove(row.id);
}

// 參數寫 unknown：型別標註只約束自己的程式，擋不住網路。
export async function renameBooking(id: unknown, title: unknown) {
  const row = mine(id);
  if ("ok" in row) return row;
  if (typeof title !== "string" || !title.trim() || title.length > 100) return refuse(400, "E-4012");
  rename(row.id, title.trim());
  return { ok: true as const };
}
