"use client";
import { useEffect, useState, type ReactNode } from "react";
import type { Booking } from "../../shared/domain.ts";
import { bookingsOn } from "../db.ts"; // 看起來只是呼叫一個函式

export function Fold({ title }: { title: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const [rows, setRows] = useState<Booking[]>([]);
  useEffect(() => { void bookingsOn("2026-12-02").then(setRows); }, []);
  return <section><button id="fold" type="button" onClick={() => setOpen(!open)}>{title}</button>{open && <p>{rows.length} 筆</p>}</section>;
}
