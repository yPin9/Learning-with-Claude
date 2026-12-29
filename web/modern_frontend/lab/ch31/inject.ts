// 有人把會議主旨取成一段 HTML。同一份資料用四種寫法放進頁面，看哪一種會執行。
import "./env.ts";
import { Writable } from "node:stream";
import { createElement } from "react";
import { renderToPipeableStream, renderToString } from "react-dom/server";
import { withBrowser } from "../tools/stage.ts";
import { safeJson } from "./src/data.ts";

const TITLE = "週會</script><script>globalThis.hacked = true</script>";
const board = { bookings: [{ id: 1, title: TITLE }] };
const json = JSON.stringify(board);
const tag = (props: object, child?: string) => renderToString(createElement("script", { id: "d", type: "application/json", ...props }, child));
const viaOption = () => new Promise<string>((done) => {
  let s = "";
  const { pipe } = renderToPipeableStream(createElement("p"), {
    bootstrapScriptContent: `globalThis.board = ${json}`,
    onAllReady() { pipe(new Writable({ write(c, _e, next) { s += c; next(); }, final(cb) { cb(); done(s); } })); },
  });
});

const WAYS: [string, string][] = [
  ["字串樣板直接串接", `<script id="d" type="application/json">${json}</script>`],
  ["dangerouslySetInnerHTML＋JSON.stringify", tag({ dangerouslySetInnerHTML: { __html: json } })],
  ["dangerouslySetInnerHTML＋safeJson", tag({ dangerouslySetInnerHTML: { __html: safeJson(board) } })],
  ["當成 <script> 的 children", tag({}, json)],
  ["bootstrapScriptContent", await viaOption()],
];
let bad = 0;
await withBrowser(async (browser) => {
  for (const [name, html] of WAYS) {
    const page = await browser.newPage();
    await page.setContent(`<!doctype html><body>${html}</body>`);
    const r = await page.evaluate(() => {
      const g = globalThis as unknown as { hacked?: boolean; board?: unknown };
      let title = "解析失敗";
      try { title = ((g.board ?? JSON.parse(document.querySelector("#d")!.textContent!)) as { bookings: { title: string }[] }).bookings[0]!.title; } catch { /* 被截斷的 JSON */ }
      return { hacked: g.hacked === true, title };
    });
    if (r.hacked) bad++;
    console.log(`${r.hacked ? "被執行" : "安全　"}｜${name}｜${r.title === TITLE ? "資料完整" : r.title}`);
    await page.close();
  }
});
console.log(safeJson(board));
console.log(tag({}, json));
if (bad !== 2) { console.log("預期剛好兩種寫法會出事"); process.exitCode = 1; }
