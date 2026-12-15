// infra：把紀錄寫到 stdout（真實系統會寫檔或送進 log pipeline）。
import { appendFileSync } from "node:fs";
import type { Share } from "../domain/allocate.ts";

export function audit(shares: Share[]): void {
  appendFileSync("/dev/stdout", JSON.stringify(shares) + "\n");
}
