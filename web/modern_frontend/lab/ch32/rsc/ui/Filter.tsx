"use client";
import { useState, type ReactNode } from "react";

/** 只知道名稱和「一塊畫好的東西」，不知道那一塊是怎麼來的。 */
export function Filter({ items }: { items: { name: string; row: ReactNode }[] }) {
  const [query, setQuery] = useState("");
  const shown = items.filter((i) => i.name.toLowerCase().includes(query.trim().toLowerCase()));
  return (
    <section>
      <label>找會議室 <input id="query" value={query} onChange={(e) => setQuery(e.target.value)} /></label>
      <ul id="rooms">{shown.map((i) => <li key={i.name}>{i.row}</li>)}</ul>
    </section>
  );
}
