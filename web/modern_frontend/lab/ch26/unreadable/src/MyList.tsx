import { useBoard } from "./BoardContext.tsx";
import { useBookings } from "./useBookings.ts";
import { useCancel } from "./useCancel.ts";

export function MyList() {
  const { date, me } = useBoard();
  const { bookings, loading, failed, unreadable } = useBookings(date); // 和格子用同一份快取，不必經過 context 傳
  const cancel = useCancel();
  const mine = bookings.filter((b) => b.owner === me);
  return (
    <section id="mine">
      <h2>這天由我訂的</h2>
      {mine.length === 0 && <p>{loading ? "讀取中…" : failed ? "讀不到這一天的預約" : "沒有"}</p>}
      {unreadable > 0 && <p id="unreadable">這天有 {unreadable} 筆預約的資料讀不出來，沒有畫在格子上。看起來空著的時段，訂之前請先問總務。</p>}
      <ul>
        {mine.map((b) => (
          <li key={b.id} data-id={b.id}>
            <span>{b.start}–{b.end} {b.title}</span>
            <input placeholder="給自己的備註" />
            <button type="button" onClick={() => cancel.mutate(b)}>取消</button>
          </li>
        ))}
      </ul>
      <output id="mine-message">
        {cancel.isError && cancel.variables.date === date && `「${cancel.variables.title}」沒有取消成功，還在 ${cancel.variables.start}–${cancel.variables.end}。請再試一次。`}
      </output>
    </section>
  );
}
