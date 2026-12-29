// 送出之後，使用者填的東西還在不在。每種寫法都是同樣三個欄位：下拉、文字、勾選。
import { startTransition, useActionState, useState, type FormEvent } from "react";

type Result = { error: string; sent: FormData | null };
const nothing: Result = { error: "", sent: null };
const pause = () => new Promise((r) => setTimeout(r, 30));
const Rooms = () => <><option value="">請選擇</option><option value="tokyo">Tokyo</option><option value="seoul">Seoul</option></>;

/** 非受控：值住在 DOM，送出時從 FormData 拿。 */
function Uncontrolled({ outcome, keep, remount }: { outcome: "ok" | "error" | "throw"; keep: boolean; remount?: boolean }) {
  const [result, submit] = useActionState(async (_: Result, data: FormData): Promise<Result> => {
    await pause();
    if (outcome === "throw") throw new Error("連不上伺服器");
    return outcome === "ok" ? nothing : { error: "已經有人訂了", sent: data };
  }, nothing);
  const old = (name: string) => (keep ? String(result.sent?.get(name) ?? "") : "");
  return (
    <form action={submit}>
      <select key={remount ? old("room") : ""} name="room" defaultValue={old("room")}><Rooms /></select>
      <input name="title" defaultValue={old("title")} />
      <input name="video" type="checkbox" defaultChecked={old("video") === "on"} />
      <button>送出</button>
      <output>{result.error || "沒有錯誤"}</output>
    </form>
  );
}

/** 受控：值住在 state，DOM 跟著它。 */
function Controlled({ how }: { how: string }) {
  const [room, setRoom] = useState(""), [title, setTitle] = useState(""), [video, setVideo] = useState(false);
  const [error, submit] = useActionState(async () => { await pause(); return "已經有人訂了"; }, "");
  const viaSubmit = (e: FormEvent) => { e.preventDefault(); startTransition(() => submit()); };
  const wiring = how === "submit" ? { onSubmit: viaSubmit } : { action: () => submit() };
  return (
    <form {...wiring} onReset={(e) => { if (how === "block") e.preventDefault(); }}>
      <select name="room" value={room} onChange={(e) => setRoom(e.target.value)}><Rooms /></select>
      <input name="title" value={title} onChange={(e) => setTitle(e.target.value)} />
      <input name="video" type="checkbox" checked={video} onChange={(e) => setVideo(e.target.checked)} />
      <button>送出</button>
      <output data-state={`${room || "請選擇"}、${title || "空白"}、${video ? "有勾" : "沒勾"}`}>{error || "沒有錯誤"}</output>
    </form>
  );
}

export function Reset({ how }: { how: string }) {
  if (how === "ok" || how === "error" || how === "throw") return <Uncontrolled outcome={how} keep={false} />;
  if (how === "keep") return <Uncontrolled outcome="error" keep />;
  if (how === "remount") return <Uncontrolled outcome="error" keep remount />;
  return <Controlled how={how} />;
}
