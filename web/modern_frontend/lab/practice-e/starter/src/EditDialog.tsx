import { useEffect, useRef, useState, type FormEvent } from "react";
import type { Booking } from "../../shared/domain.ts";
import { rebase, save, type Fields, type Saved } from "./data.ts";
import { explain } from "./errors.ts";

const show = (f: Fields) => `${f.start}–${f.end}「${f.title}」`;

export function EditDialog({ booking, onClose }: { booking: Booking; onClose: () => void }) {
  const [base, setBase] = useState(booking);
  const [mine, setMine] = useState<Fields>(booking);
  const [result, setResult] = useState<Saved | null>(null);
  const [pending, setPending] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => { dialog.current?.showModal(); }, []);

  async function send(from: Booking, fields: Fields) {
    if (pending) return;
    setPending(true);
    const r = await save(from, fields);
    setPending(false);
    if (r.is === "saved") onClose(); else setResult(r);
  }
  function submit(e: FormEvent) { e.preventDefault(); void send(base, mine); }
  function keepMine(theirs: Booking) {
    const next = rebase(base, mine, theirs);
    setBase(theirs); // 使用者看過這一版了，下一次就以它為準
    setMine(next);
    void send(theirs, next);
  }
  const field = (id: "title" | "start" | "end") => ({ id: `edit-${id}`, value: mine[id], onChange: (e: { target: { value: string } }) => setMine({ ...mine, [id]: e.target.value }) });

  return (
    <dialog id="edit" ref={dialog} aria-labelledby="edit-heading" onClose={(e) => { if (!e.currentTarget.open) onClose(); }}>
      <form onSubmit={submit}>
        <h2 id="edit-heading">修改預約</h2>
        <label>主旨 <input {...field("title")} /></label>
        <label>開始 <input {...field("start")} type="time" step={1800} /></label>
        <label>結束 <input {...field("end")} type="time" step={1800} /></label>
        <button id="edit-save" aria-disabled={pending}>{pending ? "儲存中…" : "儲存"}</button>{" "}
        <button type="button" onClick={onClose}>不改了</button>
        <output id="edit-message">
          {result?.is === "refused" && explain(result.error, mine).text}
          {result?.is === "unsure" && "連不上伺服器，不確定有沒有改到。內容都還在，再按一次儲存就好。"}
        </output>
        {result?.is === "stale" && (
          <div id="clash" role="alert">
            <p>你在改的時候，這筆預約已經被改成 <strong id="theirs">{show(result.theirs)}</strong>。你要改成 <strong id="yours">{show(mine)}</strong>。要用哪一個？也可以先改上面的內容再選。</p>
            <button id="keep-mine" type="button" onClick={() => keepMine(result.theirs)}>用我的修改</button>{" "}
            <button id="take-theirs" type="button" onClick={onClose}>留下現在的</button>
          </div>
        )}
      </form>
    </dialog>
  );
}
