import { useQuery } from "@tanstack/react-query";
import { useBoard } from "./BoardContext.tsx";
import { bookingsOn, client } from "./queries.ts";
import { useCancel, useCanceling } from "./useCancel.ts";

export function MyList() {
  const { date, me } = useBoard();
  const { data: bookings = [], isPending: loading, isError: failed } = useQuery(bookingsOn(date), client); // 沒有扣掉正在取消的
  const going = useCanceling();
  const cancel = useCancel();
  const mine = bookings.filter((b) => b.owner === me);
  return (
    <section id="mine">
      <h2>這天由我訂的</h2>
      {mine.length === 0 && <p>{loading ? "讀取中…" : failed ? "讀不到這一天的預約" : "沒有"}</p>}
      <ul>
        {mine.map((b) => (
          <li key={b.id} data-id={b.id}>
            <span>{b.start}–{b.end} {b.title}</span>
            <input placeholder="給自己的備註" />
            {/* 列還在，備註就還在。用 aria-disabled，焦點不會掉（Ch 21）。 */}
            <button type="button" aria-disabled={going.includes(b.id)} onClick={() => { if (!going.includes(b.id)) cancel.mutate(b); }}>{going.includes(b.id) ? "取消中…" : "取消"}</button>
          </li>
        ))}
      </ul>
      <output id="mine-message">
        {cancel.isError && cancel.variables.date === date && `「${cancel.variables.title}」沒有取消成功，還在 ${cancel.variables.start}–${cancel.variables.end}。請再試一次。`}
      </output>
    </section>
  );
}
