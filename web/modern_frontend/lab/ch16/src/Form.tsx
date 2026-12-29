// 用 reducer 管理的表單。元件只說「發生了什麼」，怎麼變由 reduce 決定。
import { useReducer } from "react";
import { empty, reduce, type Fields } from "./rules.ts";

const SAY = { editing: "", sending: "送出中…", done: "訂好了", failed: "沒有訂到" };

export function ReducerForm() {
  const [form, dispatch] = useReducer(reduce, empty);
  const field = (name: keyof Fields, label: string) => (
    <label>{label} <input id={name} value={form[name]} onChange={(e) => dispatch({ type: "typed", field: name, value: e.target.value })} /></label>
  );
  async function submit() {
    dispatch({ type: "submitted" });
    const { room, title, start, end } = form;
    const res = await fetch("/api/bookings", { method: "POST", body: JSON.stringify({ room, title, start, end, date: "2026-12-02" }) });
    if (res.ok) dispatch({ type: "succeeded" });
    else dispatch({ type: "failed", code: ((await res.json()) as { code: string }).code }); // 示範用，正式程式要檢查
  }
  return (
    <>
      {["16:00", "17:00"].map((start) => <button key={start} type="button" onClick={() => dispatch({ type: "picked", room: "seoul", start })}>Seoul {start}</button>)}
      {field("room", "會議室")}{field("title", "主旨")}{field("start", "開始")}{field("end", "結束")}
      <button type="button" id="submit" disabled={form.status.is === "sending"} onClick={() => void submit()}>送出</button>
      <p id="message">{SAY[form.status.is]}</p>
    </>
  );
}
