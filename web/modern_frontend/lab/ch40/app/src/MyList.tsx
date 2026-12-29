import { useBoard } from "./BoardContext.tsx";
import { cancel, keep } from "./cancels.ts";
import { useLine } from "./line.ts";

export function MyList() {
  const { bookings, me, reload } = useBoard();
  const { cancels } = useLine();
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
            {cancels.includes(b.id) ? (
              <>
                <p className="waiting">連上網路後會取消，在那之前時段還保留著。</p>
                <button type="button" onClick={() => keep(b.id)}>不取消了</button>
              </>
            ) : (
              <button type="button" onClick={() => cancel(b.id).then(reload)}>取消</button>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
