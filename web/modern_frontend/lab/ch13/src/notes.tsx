// 重現 FE-03：每列有一個沒受控的備註框。網址 /notes?key=id|index|random。
import type { Booking } from "../../shared/domain.ts";
import { createRoot } from "../mini/react.ts";

type Mine = Pick<Booking, "id" | "start" | "end" | "title">;
const MINE: Mine[] = [
  { id: 1, start: "10:00", end: "11:00", title: "週會" },
  { id: 2, start: "14:00", end: "16:00", title: "客戶簡報" },
];

export function showNotes(container: HTMLElement, how: string | null): void {
  const root = createRoot(container);
  const keyOf = (b: Mine, i: number) => (how === "index" ? i : how === "random" ? Math.random() : b.id);
  function draw(mine: Mine[]): void {
    root.render(
      <section id="mine">
        <button type="button" onClick={() => draw(mine)}>重畫</button>
        <button type="button" onClick={() => draw(mine.toReversed())}>反轉</button>
        <ul>
          {mine.map((b, i) => (
            <li key={keyOf(b, i)} data-id={b.id}>
              <span>{b.start}–{b.end} {b.title}</span>
              <input placeholder="給自己的備註" />
              <button type="button" className="cancel" onClick={() => draw(mine.filter((x) => x.id !== b.id))}>取消</button>
            </li>
          ))}
        </ul>
      </section>,
    );
  }
  draw(MINE);
}
