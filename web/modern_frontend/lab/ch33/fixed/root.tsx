import { cancelBooking } from "./actions.ts";
import { all } from "./db.ts";
import { currentUser } from "./session.ts";
import { Hello } from "./ui/Hello.tsx";
import { Rename } from "./ui/Rename.tsx";

export function Root() {
  const me = currentUser();
  return (
    <html lang="zh-Hant-TW">
      <head><meta charSet="utf-8" /><title>我的預約</title></head>
      <body>
        {me ? <Hello name={me.name} /> : <p id="hello">請先登入</p>}
        <ul>
          {all().map((b) => (
            <li key={b.id} data-id={b.id}>
              {b.date} {b.start} {b.title}
              {b.owner === me?.id && (
                <>
                  <form action={cancelBooking}><input type="hidden" name="id" value={b.id} /><button>取消</button></form>
                  <Rename id={b.id} title={b.title} />
                </>
              )}
            </li>
          ))}
        </ul>
      </body>
    </html>
  );
}
