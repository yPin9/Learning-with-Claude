// 每個請求的資訊由 serve.ts 放進 AsyncLocalStorage，正式框架的 cookies()、headers() 也是同一類做法。
import "server-only";
import type { AsyncLocalStorage } from "node:async_hooks";
import { users, type User } from "./db.ts";

export type Ctx = { cookie: string; status: number };
declare global { var __ctx: AsyncLocalStorage<Ctx>; }

const SESSIONS: Record<string, string> = { "s-yijun": "yijun", "s-azhe": "azhe" }; // 示範用；真的要用長亂數
export function currentUser(): User | null {
  const token = globalThis.__ctx.getStore()?.cookie.match(/(?:^|; )session=([^;]+)/)?.[1];
  return users.find((u) => u.id === SESSIONS[token ?? ""]) ?? null;
}

export type Refused = { ok: false; code: string };
/** 拒絕：設定 HTTP 狀態碼，並回傳一個不洩漏細節的代碼。 */
export function refuse(status: number, code: string): Refused {
  const ctx = globalThis.__ctx.getStore();
  if (ctx) ctx.status = status;
  return { ok: false, code };
}
