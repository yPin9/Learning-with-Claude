import type { Booking } from "../../shared/domain.ts";
import { useData, useShownDay } from "./BoardContext.tsx";
import { useCancel } from "./data.ts";
import { formatDate } from "./format.ts";

const when = (b: Booking) => `${formatDate(b.date)} ${b.start}–${b.end}「${b.title}」`;

export function MyList({ onAdjust }: { onAdjust: (b: Booking) => void }) {
  const { me } = useData(), day = useShownDay();
  const { notices, cancel, undo } = useCancel();
  const mine = day.status === "ready" ? day.rows.filter((b) => b.owner === me) : [];
  return (
    <section id="mine">
      <h2>這天由我訂的</h2>
      {mine.length === 0 && <p>{day.status === "loading" ? "讀取中…" : day.status === "failed" ? "讀不到" : "沒有"}</p>}
      <ul>
        {mine.map((b) => (
          <li key={b.id} data-id={b.id}>
            <span>{b.start}–{b.end} {b.title}</span>
            <input placeholder="給自己的備註" aria-label={`給自己的備註：${b.title}`} />
            <button type="button" className="adjust" data-adjust={b.id} onClick={() => onAdjust(b)}>調整</button>
            <button type="button" className="cancel" onClick={() => cancel(b)}>取消</button>
          </li>
        ))}
      </ul>
      <output id="mine-message">
        {notices.map((n) => (
          <span key={n.booking.id}>
            {n.is === "canceled" && <>已取消 {when(n.booking)}。{n.text}<button type="button" className="undo" onClick={() => undo(n.booking)}>復原</button></>}
            {n.is === "restoring" && <>正在訂回 {when(n.booking)}…</>}
            {(n.is === "failed" || n.is === "taken") && <>{when(n.booking)}：{n.text}</>}
          </span>
        ))}
      </output>
    </section>
  );
}
