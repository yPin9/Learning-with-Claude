// 只拿型別：編譯成 JS 後這行 import 會消失。
import type { Row } from "../infra/db.ts";
export const toRow = (id: number, cents: number): Row => ({ id, cents });
