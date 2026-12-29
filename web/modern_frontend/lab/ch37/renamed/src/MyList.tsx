import { useEffect, useState } from "react";
import type { Booking } from "../../shared/domain.ts";
import { cancelBooking } from "./api.ts";
import { useBoard } from "./BoardContext.tsx";

/** 一小時內要開始的會議，顯示還有幾分鐘。每 30 秒看一次時鐘。 */
function Soon({ booking }: { booking: Booking }) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(t);
  }, []);
  const left = Math.ceil((Date.parse(`${booking.date}T${booking.start}:00+08:00`) - now) / 60_000);
  return left > 0 && left <= 60 ? <strong>再 {left} 分鐘開始</strong> : null;
}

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
            <span>{b.start}–{b.end} {b.title}</span> <Soon booking={b} />
            <input placeholder="給自己的備註" />
            <button type="button" aria-label="刪除附件" onClick={() => cancelBooking(b.id).then(reload)}>取消</button>
          </li>
        ))}
      </ul>
    </section>
  );
}
