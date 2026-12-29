import type { Booking } from "../../shared/domain.ts";
import "./stlye.css";

export function log(message) {
  console.log(message);
}
export function guest(b: Booking): string {
  return b.bookedFor.toUpperCase();
}
export function firstTitle(list: Booking[]): string {
  return list[0].title;
}
export const cleared: { bookedFor?: string } = { bookedFor: undefined };
export function verb(kind: "created" | "deleted"): string | undefined {
  if (kind === "created") return "新增";
}
