import { startTransition, useActionState, useEffect, useRef, useState, type FormEvent } from "react";
import { toMinutes, toTime, type BookingDraft } from "../../shared/domain.ts";
import { createBooking, RequestFailed } from "./api.ts";
import { useBoard } from "./BoardContext.tsx";
import { explain, OFFLINE, type FieldId, type Problem } from "./errors.ts";
import { formatDate } from "./format.ts";
import "./form.css";

type Fields = { room: string; title: string; start: string; end: string; bookedFor: string };
type Sent = { fields: Fields; date: string };
/** about：這個結果說的是哪一份內容。內容一改，結果就不再顯示，不必有人記得去清掉它。 */
type Result = { is: "none" } | { is: "done"; about: Sent; text: string } | { is: "failed"; about: Sent; problem: Problem };

const EMPTY: Fields = { room: "", title: "", start: "", end: "", bookedFor: "" };
const plus = (time: string, minutes: number) => toTime(toMinutes(time) + minutes);

export function BookingForm() {
  const { rooms, date, selection, reload } = useBoard();
  const [fields, setFields] = useState(EMPTY);
  const [picked, setPicked] = useState<{ selection: typeof selection; date: string }>({ selection: null, date });
  const attempt = useRef({ body: "", key: "" });
  const form = useRef<HTMLFormElement>(null);

  const [result, send, pending] = useActionState(async (_: Result, sent: Sent): Promise<Result> => {
    const draft: BookingDraft = { ...sent.fields, date: sent.date }, body = JSON.stringify(draft);
    // 內容相同就是同一次嘗試，沿用同一把鑰匙；後端看到用過的鑰匙，只會回上次的結果。
    if (attempt.current.body !== body) attempt.current = { body, key: crypto.randomUUID() };
    try {
      const b = await createBooking(draft, { "idempotency-key": attempt.current.key });
      attempt.current = { body: "", key: "" };
      const next = { ...sent.fields, title: "", bookedFor: "" };
      startTransition(() => setFields(next)); // await 之後要再包一次，才會和回傳的結果一起出現
      reload();
      const room = rooms.find((r) => r.id === b.room)?.name ?? b.room;
      return { is: "done", about: { fields: next, date: sent.date }, text: `訂好了：${formatDate(b.date)} ${b.start}–${b.end}，${room}「${b.title}」` };
    } catch (e) {
      if (e instanceof RequestFailed && e.body.code === "E-4090") reload(); // 畫面上的格子過期了，順便更新
      return { is: "failed", about: sent, problem: e instanceof RequestFailed ? explain(e.body, draft) : OFFLINE };
    }
  }, { is: "none" });

  // 選了新的時段就帶進來。送出中先不動，等結果回來再套用。
  if (selection !== picked.selection && !pending) {
    setPicked({ selection, date });
    if (selection) setFields({ ...fields, ...selection, end: plus(selection.start, 60) });
  }

  const fresh = result.is !== "none" && result.about.fields === fields && result.about.date === date;
  const problem = fresh && result.is === "failed" ? result.problem : null;
  useEffect(() => { // 外部系統是瀏覽器的焦點：失敗的結果出現後，把人帶到要改的那一欄
    if (result.is === "failed" && result.problem.field) form.current?.querySelector<HTMLElement>(`#${result.problem.field}`)?.focus();
  }, [result]);

  function change(id: keyof Fields, value: string) {
    if (pending) return;
    const next = { ...fields, [id]: value };
    if (id === "start" && value && fields.start && fields.end) next.end = plus(value, toMinutes(fields.end) - toMinutes(fields.start)); // 會議長度不變
    setFields(next);
  }
  function submit(e: FormEvent) {
    e.preventDefault();
    if (!pending) startTransition(() => send({ fields, date }));
  }
  const bind = (id: FieldId) => ({
    id, value: fields[id], required: true,
    onChange: (e: { target: { value: string } }) => change(id, e.target.value),
    ...(problem?.field === id && { "aria-invalid": true, "aria-describedby": `${id}-error` }),
  });
  const hint = (id: FieldId) => problem?.field === id && <span id={`${id}-error`} className="error">{problem.text}</span>;

  return (
    <form ref={form} onSubmit={submit}>
      <h2>訂會議室</h2>
      <p>日期 <strong id="form-date">{formatDate(date)}</strong></p>
      <output id="moved">{fields.start && picked.date !== date ? `這個時段是在 ${formatDate(picked.date)} 選的，現在送出會訂在 ${formatDate(date)}。` : ""}</output>
      <label>
        會議室
        <select {...bind("room")}>
          <option value="">請選擇</option>
          {rooms.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
        </select>
      </label>
      {hint("room")}
      <label>主旨 <input {...bind("title")} autoComplete="off" /></label>
      {hint("title")}
      <label>開始 <input {...bind("start")} type="time" step={1800} /></label>
      {hint("start")}
      <label>結束 <input {...bind("end")} type="time" step={1800} /></label>
      {hint("end")}
      <label>替誰訂（可不填） <input id="for" value={fields.bookedFor} onChange={(e) => change("bookedFor", e.target.value)} autoComplete="off" /></label>
      <button id="submit" aria-disabled={pending}>{pending ? "送出中…" : "送出"}</button>
      <output id="message">{fresh && result.is === "done" ? result.text : problem && !problem.field ? problem.text : ""}</output>
    </form>
  );
}
