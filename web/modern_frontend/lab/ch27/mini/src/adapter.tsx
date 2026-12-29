// 自寫路由用的連結與表單。連結就是普通的 <a>，點擊由 router.ts 統一處理。
import { useState, type FormEvent, type ReactNode } from "react";
import { refresh, unsaved } from "./router.ts";

export function Link({ to, stay, children }: { to: string; stay?: boolean; children: ReactNode }) {
  return <a href={to} data-stay={stay}>{children}</a>;
}

export function BookForm({ room, date }: { room: string; date: string }) {
  const [message, setMessage] = useState("");
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget, title = new FormData(form).get("title");
    const res = await fetch("/api/bookings", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ room, date, title, start: "18:00", end: "18:30" }) });
    if (!res.ok) return setMessage("沒有訂成");
    unsaved.dirty = false;
    form.reset();
    setMessage("訂好了");
    refresh();
  }
  return (
    <form onSubmit={submit} onInput={(e) => { unsaved.dirty = new FormData(e.currentTarget).get("title") !== ""; }}>
      <label>訂 18:00–18:30，主旨 <input id="title" name="title" /></label> <button>送出</button> <output>{message}</output>
    </form>
  );
}
