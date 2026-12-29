// SSE 的原始格式，以及用 Last-Event-ID 補送。端點自己寫，不用假後端那一個。
import type { ServerResponse } from "node:http";
import { start } from "../server/api.ts";
import { check, finish } from "../tools/check.ts";
import { withBrowser } from "../tools/stage.ts";

const KEEP = 3; // 只留最近幾筆，記憶體才不會無限長大
let sent: { id: number; text: string }[] = [], last = 0;
const open = new Set<ServerResponse>(), asked: string[] = [];
const frame = (e: { id: number; text: string }) => `id: ${e.id}\nevent: change\ndata: ${e.text}\n\n`;

function connect(res: ServerResponse, lastId: string | undefined) {
  res.writeHead(200, { "content-type": "text/event-stream", "cache-control": "no-store" });
  res.write("retry: 200\n: 這行是註解，用來保持連線\n\n");
  open.add(res);
  res.on("close", () => open.delete(res));
  if (lastId === undefined) return; // 第一次連線，沒有東西要補
  const seen = Number(lastId), missing = sent.filter((e) => e.id > seen);
  // 缺的那幾筆都還在，才能補；已經丟掉，或編號比現在還大（伺服器重開過），就請對方整份重抓。
  if (seen <= last && missing.length === last - seen) for (const e of missing) res.write(frame(e));
  else res.write(`id: ${last}\nevent: reset\ndata:\n\n`);
}
function change(text: string) {
  sent = [...sent, { id: ++last, text }].slice(-KEEP);
  for (const res of open) res.write(frame(sent.at(-1)!)); // 上一行剛放進去
}
const PAGE = `<!doctype html><meta charset="utf-8"><script>
  window.got = []; const s = new EventSource("/events");
  s.addEventListener("change", (e) => got.push(e.data));
  s.addEventListener("reset", () => got.push("整份重抓"));
</script>`;
const server = await start({ handler: (req, res) => {
  if (req.url === "/events") { const id = req.headers["last-event-id"]; asked.push(String(id ?? "沒有")); connect(res, id as string | undefined); return true; } // 這個標頭不會重複
  if (req.url === "/") { res.writeHead(200, { "content-type": "text/html" }).end(PAGE); return true; }
  return false;
} });
const until = async (ok: () => boolean) => { for (let i = 0; i < 200 && !ok(); i++) await new Promise((r) => setTimeout(r, 20)); if (!ok()) throw new Error("等不到連線"); };
try {
  await withBrowser(async (browser) => {
    const page = await browser.newPage();
    await page.goto(server.url);
    await until(() => open.size === 1);
    const res = await fetch(`${server.url}/events`), reader = res.body!.pipeThrough(new TextDecoderStream()).getReader(); // SSE 一定有 body
    let raw = (await reader.read()).value ?? "";
    change("訂了 Seoul 16:00");
    raw += (await reader.read()).value ?? "";
    await reader.cancel();
    await until(() => open.size === 1);
    console.log(`-- 線路上的樣子\n${raw.trimEnd()}`);
    const cut = async (changes: string[]) => {
      for (const r of open) r.destroy();
      await until(() => open.size === 0);
      for (const c of changes) change(c);
      await until(() => open.size === 1);
      await page.waitForTimeout(100);
      return (await page.evaluate("got.splice(0)")) as string[]; // 上面的頁面只放字串
    };
    await page.evaluate("got.splice(0)");
    const two = await cut(["甲", "乙"]);
    console.log(`-- 斷線期間 2 筆\n瀏覽器重連時帶著 Last-Event-ID: ${asked.at(-1)}，收到 ${two.join("、")}`);
    const many = await cut(["丙", "丁", "戊", "己", "庚"]);
    console.log(`-- 斷線期間 5 筆，伺服器只留 ${KEEP} 筆\n瀏覽器重連時帶著 Last-Event-ID: ${asked.at(-1)}，收到 ${many.join("、")}`);
    check("缺的都還在就補送", two.join() === "甲,乙");
    check("缺的已經丟掉，就明說要整份重抓", many.join() === "整份重抓");
  });
} finally { for (const r of open) r.destroy(); await server.close(); }
finish();
