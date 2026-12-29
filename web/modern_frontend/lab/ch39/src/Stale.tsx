// 物件自己改自己，參考不變。不用編譯器時正常，用了就停在舊畫面。
import { useState } from "react";

class RoomFilter {
  #query = "";
  #rooms = ["Taipei", "Tokyo", "Seoul"];
  type(text: string): void { this.#query = text; }
  rows(): string[] { return this.#rooms.filter((r) => r.toLowerCase().includes(this.#query)); }
}
export function Stale() {
  const [filter] = useState(() => new RoomFilter());
  const [, redraw] = useState(0);
  return (
    <div>
      <input id="filter" onChange={(e) => { filter.type(e.target.value); redraw((n) => n + 1); }} />
      <p id="rows">{filter.rows().join("、")}</p>
    </div>
  );
}
