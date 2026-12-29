import { bookings as api } from "./bookingsClient.ts";
import { useBoard } from "./BoardContext.tsx";

export function MyList() {
  const { bookings, me, reload } = useBoard();
  const mine = bookings.filter((b) => b.owner === me);
  return (
    <section id="mine">
      <h2>這天由我訂的</h2>
      {mine.length === 0 && <p>沒有</p>}
      <ul>
        {mine.map((b) => (
          <li key={b.id} data-id={b.id}>
            <span>{b.start}–{b.end} {b.title}</span>
            <input placeholder="給自己的備註" />
            <button type="button" onClick={() => api.cancel(b.id).then(reload)}>取消</button>
          </li>
        ))}
      </ul>
    </section>
  );
}
