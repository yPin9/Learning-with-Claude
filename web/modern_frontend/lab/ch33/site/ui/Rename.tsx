"use client";
import { renameBooking } from "../actions.ts";

export function Rename({ id, title }: { id: number; title: string }) {
  return <button type="button" onClick={() => { const next = prompt("新的主旨", title); if (next) void renameBooking(id, next); }}>改主旨</button>;
}
