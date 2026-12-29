"use server";
declare global { var __got: string; }
export async function act(bound: { bookingId: number }): Promise<void> { globalThis.__got = `bind：${bound.bookingId}`; }
