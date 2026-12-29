import { toMinutes, type Booking } from "../shared/domain.ts";

const TIME = /^([01]\d|2[0-3]):[0-5]\d$/;
export function isBooking(v: unknown): v is Booking {
  if (typeof v !== "object" || v === null) return false;
  const b = v as Record<string, unknown>;
  return typeof b.id === "number" && typeof b.room === "string" && typeof b.title === "string" && typeof b.date === "string"
    && typeof b.start === "string" && TIME.test(b.start) && typeof b.end === "string" && TIME.test(b.end)
    && typeof b.owner === "string" && (b.bookedFor === null || typeof b.bookedFor === "string") && typeof b.version === "number"
    && toMinutes(b.start) < toMinutes(b.end);
}
export const parse = (v: unknown): Booking | null => (isBooking(v) ? v : null);
