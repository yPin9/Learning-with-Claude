import { useState } from "react";
import type { Booking } from "../../shared/domain.ts";
import { cancelBooking, RequestFailed } from "./api.ts";
import { useData } from "./BoardContext.tsx";

type Outcome = { booking: Booking; is: "canceling" | "canceled" | "failed" | "unsure" };
const SAY = { canceling: "正在取消…", canceled: "已取消。", failed: "沒有取消成功，還在原本的時段。", unsure: "沒有收到明確的答覆，不確定有沒有取消。請看清單上還在不在。" };

export function MyList() {
  const { bookings, date, me, loading, failed, reload, replace } = useData();
  const [outcomes, setOutcomes] = useState<Outcome[]>([]);
  const say = (o: Outcome) => setOutcomes((all) => [...all.filter((x) => x.booking.id !== o.booking.id), o]);
  const mine = bookings.filter((b) => b.owner === me);

  async function cancel(booking: Booking) {
    if (outcomes.some((o) => o.booking.id === booking.id && o.is === "canceling")) return;
    say({ booking, is: "canceling" });
    const problem = await cancelBooking(booking.id).then(() => null, (e: unknown) => e);
    // 已經不在了（E-4040）就是取消成功：多半是上次成功但回應弄丟
    const done = !problem || (problem instanceof RequestFailed && problem.body.code === "E-4040");
    say({ booking, is: done ? "canceled" : problem instanceof RequestFailed && problem.status < 500 ? "failed" : "unsure" });
    if (done) replace(booking.id, null); else reload();
  }

  return (
    <section id="mine">
      <h2>這天由我訂的</h2>
      {mine.length === 0 && <p>{loading ? "讀取中…" : failed ? "讀不到這一天的預約" : "沒有"}</p>}
      <ul>
        {mine.map((b) => (
          <li key={b.id} data-id={b.id}>
            <span>{b.start}–{b.end} {b.title}</span>
            <input placeholder="給自己的備註" aria-label={`給自己的備註：${b.title}`} />
            <button type="button" onClick={() => void cancel(b)}>取消</button>
          </li>
        ))}
      </ul>
      <output id="mine-message">
        {outcomes.filter((o) => o.booking.date === date).map((o) => <span key={o.booking.id}>「{o.booking.title}」{SAY[o.is]}</span>)}
      </output>
    </section>
  );
}
