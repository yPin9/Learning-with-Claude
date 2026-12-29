import * as z from "zod/mini";
import { toMinutes, type Booking } from "../shared/domain.ts";

const time = z.string().check(z.regex(/^([01]\d|2[0-3]):[0-5]\d$/, "要 HH:mm"));
export const schema = z.object({
  id: z.number(), room: z.string(), title: z.string(), date: z.string(), start: time, end: time,
  owner: z.string(), bookedFor: z.nullable(z.string()), version: z.number(),
}).check(z.refine((b) => toMinutes(b.start) < toMinutes(b.end), "結束要晚於開始"));
export const parse = (v: unknown): Booking | null => { const r = schema.safeParse(v); return r.success ? r.data : null; };
