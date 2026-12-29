// 連按兩下，送出幾次；送出中，鍵盤焦點還在不在按鈕上。
import { useActionState } from "react";
import { useFormStatus } from "react-dom";

const post = () => fetch("/api/bookings", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ room: "seoul", title: "面談", date: "2026-12-02", start: "16:00", end: "17:00" }) });

/** useFormStatus 讀的是「外面最近的 <form>」，所以按鈕要是獨立的元件。 */
function Send() {
  const { pending } = useFormStatus();
  return <button disabled={pending}>{pending ? "送出中…" : "送出"}</button>;
}

export function Twice({ how }: { how: string }) {
  const [message, submit, pending] = useActionState(async () => ((await post()).ok ? "訂好了" : "失敗"), "");
  return (
    <form action={submit} onSubmit={(e) => { if (how === "aria" && pending) e.preventDefault(); }}>
      {how === "disabled" ? <Send /> : <button aria-disabled={how === "aria" && pending}>送出</button>}
      <output>{message}</output>
    </form>
  );
}
