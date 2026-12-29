import { useActionState, useState } from "react";
import { toMinutes, toTime, type ApiError } from "../../shared/domain.ts";
import { createBooking, RequestFailed } from "./api.ts";
import { useBoard } from "./BoardContext.tsx";

const FIELD: Record<string, string> = { room: "會議室", title: "主旨", date: "日期", start: "開始時間", end: "結束時間" };
function explain({ code, field = "", rule, conflict }: ApiError): string {
  if (code === "E-4090" && conflict) return `${conflict.start}–${conflict.end} 已經有人訂了，請換時段或會議室。`;
  if (rule === "R2") return "結束時間要晚於開始時間。";
  if (rule === "R3") return "會議室開放時間是 08:00 到 20:00。";
  if (rule === "P1") return "單次最長 4 小時。";
  if (rule === "past") return "這個時間已經過了。";
  return `請檢查${FIELD[field] ?? "內容"}。`;
}

export function BookingForm() {
  const { rooms, date, selection, reload } = useBoard();
  const [room, setRoom] = useState("");
  const [title, setTitle] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [bookedFor, setBookedFor] = useState("");

  // 選了新的時段就帶進表單。在 render 裡比對前一次的值，不必多跑一輪 effect。
  const [seen, setSeen] = useState(selection);
  if (selection !== seen) {
    setSeen(selection);
    if (selection) {
      setRoom(selection.room);
      setStart(selection.start);
      setEnd(toTime(toMinutes(selection.start) + 60));
    }
  }

  const [message, submit, pending] = useActionState(async () => {
    try {
      await createBooking({ room, title, date, start, end, bookedFor });
      setTitle("");
      reload();
      return "訂好了";
    } catch (err) {
      return err instanceof RequestFailed ? explain(err.body) : "連不上伺服器，內容都還在，請再試一次。";
    }
  }, "");

  return (
    <form action={submit}>
      <h2>訂會議室</h2>
      <label>
        會議室
        <select id="room" value={room} onChange={(e) => setRoom(e.target.value)}>
          <option value="">請選擇</option>
          {rooms.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
        </select>
      </label>
      <label>主旨 <input id="title" value={title} onChange={(e) => setTitle(e.target.value)} /></label>
      <label>開始 <input id="start" type="time" step={1800} value={start} onChange={(e) => setStart(e.target.value)} /></label>
      <label>結束 <input id="end" type="time" step={1800} value={end} onChange={(e) => setEnd(e.target.value)} /></label>
      <label>替誰訂（可不填） <input id="for" value={bookedFor} onChange={(e) => setBookedFor(e.target.value)} /></label>
      <button id="submit" disabled={pending}>{pending ? "送出中…" : "送出"}</button>
      <output id="message">{message}</output>
    </form>
  );
}
