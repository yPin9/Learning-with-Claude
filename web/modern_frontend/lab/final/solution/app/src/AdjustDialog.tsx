import { useEffect, useRef, useState, type FormEvent } from "react";
import { toMinutes, toTime, type Booking, type Room } from "../../shared/domain.ts";
import { save, show, type Place, type Saved } from "./adjust.ts";
import { formatDate } from "./format.ts";

type Props = {
  booking: Booking; // 打開那一刻看到的樣子，之後清單更新也不跟著變
  /** 拖曳沒有成功時，帶著想要的位置和原因打開。 */
  tried?: { to: Place; result: Saved } | undefined;
  rooms: Room[];
  onSaved: (b: Booking) => void;
  onClose: () => void;
};

export function AdjustDialog({ booking, tried, rooms, onSaved, onClose }: Props) {
  const [base, setBase] = useState(booking);
  const [to, setTo] = useState<Place>(tried?.to ?? booking);
  const [result, setResult] = useState<Saved | null>(tried?.result ?? null);
  const [pending, setPending] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = dialog.current;
    d?.showModal();
    return () => d?.close();
  }, []);
  const at = (p: Place) => `${rooms.find((r) => r.id === p.room)?.name ?? p.room} ${show(p)}`;

  async function send(from: Booking) {
    if (pending) return;
    setPending(true);
    const r = await save(from, to);
    setPending(false);
    setResult(r);
    if (r.is === "saved") onSaved(r.booking);
  }
  function submit(e: FormEvent) { e.preventDefault(); void send(base); }
  function change(next: Partial<Place>) {
    if (pending) return;
    const p = { ...to, ...next };
    if (next.start && to.start && to.end) p.end = toTime(Math.min(toMinutes(next.start) + toMinutes(to.end) - toMinutes(to.start), 23 * 60 + 30)); // 會議長度不變
    setTo(p);
  }
  function keepMine(theirs: Booking) {
    setBase(theirs); // 使用者看過這一版了，下一次就以它為準
    void send(theirs);
  }

  return (
    <dialog id="adjust" ref={dialog} aria-labelledby="adjust-title" onClose={(e) => { if (!e.currentTarget.open) onClose(); }}>
      <form onSubmit={submit}>
        <h2 id="adjust-title">調整「{booking.title}」</h2>
        <p>{formatDate(booking.date)}{booking.bookedFor && `，替 ${booking.bookedFor} 訂的，改完請通知一聲`}</p>
        <label>會議室
          <select id="adjust-room" value={to.room} onChange={(e) => change({ room: e.target.value })}>
            {rooms.map((r) => <option key={r.id} value={r.id}>{r.name}（{r.capacity} 人）</option>)}
          </select>
        </label>
        <label>開始 <input id="adjust-start" type="time" step={1800} required value={to.start} onChange={(e) => change({ start: e.target.value })} /></label>
        <label>結束 <input id="adjust-end" type="time" step={1800} required value={to.end} onChange={(e) => change({ end: e.target.value })} /></label>
        <button id="adjust-save" aria-disabled={pending}>{pending ? "儲存中…" : "儲存"}</button>{" "}
        <button type="button" onClick={onClose}>不改了</button>
        <output id="adjust-message">
          {result?.is === "refused" && result.text}
          {result?.is === "unsure" && "沒有收到明確的答覆，不確定有沒有改成。內容都還在，再按一次儲存就好，不會改兩次。"}
        </output>
        {result?.is === "clash" && (
          <div id="clash" role="alert">
            <p>你在改的時候，這筆預約已經被移到 <strong>{at(result.theirs)}</strong>。你要的是 <strong>{at(to)}</strong>。</p>
            <button id="clash-mine" type="button" onClick={() => keepMine(result.theirs)}>照我的改</button>{" "}
            <button id="clash-theirs" type="button" onClick={() => onSaved(result.theirs)}>留下現在的</button>
          </div>
        )}
      </form>
    </dialog>
  );
}
