import { act } from "./actions.ts";

export function Root() {
  const quote = "CANARY-CLOSURE 底價 1200";
  async function accept() {
    "use server";
    globalThis.__got = `閉包：${quote}`;
  }
  return (
    <html lang="zh-Hant-TW"><head><title>報價</title></head><body>
      <form id="closure" action={accept}><button>接受</button></form>
      <form id="bind" action={act.bind(null, { bookingId: 6, note: "CANARY-BIND" })}><button>確認</button></form>
    </body></html>
  );
}
