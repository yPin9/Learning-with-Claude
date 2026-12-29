import { toMinutes, type Booking } from "../shared/domain.ts";
import { nullable, number, object, refine, string } from "./app/src/schema.ts";

const time = refine(string, (v) => /^([01]\d|2[0-3]):[0-5]\d$/.test(v), "要 HH:mm");
export const schema = refine(
  object({ id: number, room: string, title: string, date: string, start: time, end: time, owner: string, bookedFor: nullable(string), version: number }),
  (b) => toMinutes(b.start) < toMinutes(b.end), "結束要晚於開始",
);
export const parse = (v: unknown): Booking | null => { const r = schema(v); return r.ok ? r.data : null; };
