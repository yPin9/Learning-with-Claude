import { useEffect, useState, type FormEvent } from "react";
import { toMinutes, toTime } from "../../shared/domain.ts";
import { createBooking, RequestFailed } from "./api.ts";
import { useBoard } from "./BoardContext.tsx";

export function BookingForm() {
  const { rooms, date, selection, reload } = useBoard();
  const [room, setRoom] = useState("");
  const [title, setTitle] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [bookedFor, setBookedFor] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (!selection) return;
    setRoom(selection.room);
    setStart(selection.start);
    setEnd(toTime(toMinutes(selection.start) + 60));
  }, [selection]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    try {
      await createBooking({ room, title, date, start, end, bookedFor });
      setMessage("訂好了");
      setTitle("");
      reload();
    } catch (err) {
      setMessage(err instanceof RequestFailed ? `${err.body.code} 失敗` : "失敗");
    }
  }

  return (
    <form onSubmit={submit}>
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
      <button id="submit">送出</button>
      <p id="message">{message}</p>
    </form>
  );
}
