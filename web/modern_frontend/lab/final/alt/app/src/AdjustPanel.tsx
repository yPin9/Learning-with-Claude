import { useEffect, useRef, useState, type FormEvent } from "react";
import type { Booking } from "../../shared/domain.ts";
import type { Editing } from "./Board.tsx";
import { useData } from "./BoardContext.tsx";
import { rebase, save, type Fields, type Saved } from "./data.ts";
import { explain } from "./errors.ts";

export function AdjustPanel({ booking, tried, onSaved, onClose }: Editing & { onSaved: (to: Fields) => void; onClose: () => void }) {
  const { rooms } = useData();
  const [base, setBase] = useState(booking);
  const [mine, setMine] = useState<Fields>(tried?.mine ?? booking);
  const [result, setResult] = useState<Saved | null>(tried?.result ?? null);
  const [pending, setPending] = useState(false);
  const first = useRef<HTMLSelectElement>(null);
  useEffect(() => { first.current?.focus(); }, []);

  async function send(from: Booking, fields: Fields) {
    if (pending) return;
    setPending(true);
    const r = await save(from, fields);
    setPending(false);
    setResult(r);
    if (r.is === "saved") onSaved(fields);
  }
  function submit(e: FormEvent) { e.preventDefault(); void send(base, mine); }
  function keepMine(theirs: Booking) {
    const next = rebase(base, mine, theirs);
    setBase(theirs); setMine(next);
    void send(theirs, next);
  }
  const show = (f: Fields) => `${rooms.find((r) => r.id === f.room)?.name ?? f.room} ${f.start}–${f.end}「${f.title}」`;
  const gone = result?.is === "refused" && result.error.code === "E-4040";
  return (
    <section id="adjust" aria-labelledby="adjust-title">
      <form onSubmit={submit}>
        <h2 id="adjust-title">調整「{booking.title}」</h2>
        <label>會議室
          <select id="adjust-room" ref={first} value={mine.room} onChange={(e) => setMine({ ...mine, room: e.target.value })}>{rooms.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</select>
        </label>
        <label>開始 <input id="adjust-start" type="time" step={1800} value={mine.start} onChange={(e) => setMine({ ...mine, start: e.target.value })} /></label>
        <label>結束 <input id="adjust-end" type="time" step={1800} value={mine.end} onChange={(e) => setMine({ ...mine, end: e.target.value })} /></label>
        <button id="adjust-save" aria-disabled={pending}>儲存</button> <button type="button" onClick={onClose}>關閉</button>
        <output id="adjust-message">
          {gone ? "這筆已經取消了。" : result?.is === "refused" && explain(result.error, mine).text}
          {result?.is === "unsure" && "沒有收到答覆，不確定有沒有改到。再按一次儲存就好。"}
        </output>
        {result?.is === "stale" && (
          <div id="clash" role="alert">
            <p>現在是 {show(result.theirs)}，你要的是 {show(mine)}。</p>
            <button id="clash-mine" type="button" onClick={() => keepMine(result.theirs)}>用我的</button> <button id="clash-theirs" type="button" onClick={onClose}>用現在的</button>
          </div>
        )}
      </form>
    </section>
  );
}
