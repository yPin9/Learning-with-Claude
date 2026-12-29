// React Router 版的連結與表單。
import { useEffect, useState, type ReactNode } from "react";
import { Form, Link as RouterLink, useActionData, useBeforeUnload, useBlocker, useNavigation } from "react-router";

export function Link({ to, stay, children }: { to: string; stay?: boolean; children: ReactNode }) {
  return <RouterLink to={to} preventScrollReset={stay ?? false}>{children}</RouterLink>;
}

export function BookForm({ room, date }: { room: string; date: string }) {
  const [title, setTitle] = useState("");
  const result = useActionData<{ message: string; saved: boolean }>();
  const sending = useNavigation().state === "submitting";
  const [seen, setSeen] = useState(result);
  if (result !== seen) { setSeen(result); if (result?.saved) setTitle(""); }

  const blocker = useBlocker(({ currentLocation, nextLocation }) => title !== "" && currentLocation.pathname !== nextLocation.pathname);
  useEffect(() => {
    if (blocker.state !== "blocked") return;
    if (confirm("還有沒送出的內容，要離開嗎？")) blocker.proceed(); else blocker.reset();
  }, [blocker]);
  useBeforeUnload((e) => { if (title) e.preventDefault(); });

  return (
    <Form method="post" preventScrollReset>
      <input type="hidden" name="room" value={room} /><input type="hidden" name="date" value={date} />
      <label>訂 18:00–18:30，主旨 <input id="title" name="title" value={title} onChange={(e) => setTitle(e.target.value)} /></label>{" "}
      <button aria-disabled={sending}>送出</button> <output>{result?.message}</output>
    </Form>
  );
}
