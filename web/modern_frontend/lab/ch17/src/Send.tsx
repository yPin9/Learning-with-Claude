// 送出寫在 effect 裡，還是寫在事件處理函式裡。面板收合再打開時會怎樣？
import { useEffect, useState } from "react";

const draft = { room: "seoul", title: "面談", date: "2026-12-02", start: "16:00", end: "17:00" };
const post = (body: typeof draft) => fetch("/api/bookings", { method: "POST", body: JSON.stringify(body) });

function Panel({ toSend, send }: { toSend: typeof draft | null; send: () => void }) {
  useEffect(() => { if (toSend) void post(toSend); }, [toSend]);
  return <button type="button" onClick={send}>送出</button>;
}

export function Send({ fixed }: { fixed: boolean }) {
  const [open, setOpen] = useState(true), [toSend, setToSend] = useState<typeof draft | null>(null);
  return (
    <>
      <button type="button" onClick={() => setOpen(!open)}>收合</button>
      {open && <Panel toSend={toSend} send={() => { if (fixed) void post(draft); else setToSend(draft); }} />}
    </>
  );
}
