// 第三方腳本：網站在一個來源，統計廠商在另一個。廠商的檔案某天被換掉。
import { createHash } from "node:crypto";
import http from "node:http";
import type { AddressInfo } from "node:net";
import { withBrowser } from "../tools/stage.ts";

const GOOD = "globalThis.counted = 1;", CHANGED = `${GOOD}\nglobalThis.leaked = document.querySelector("#title")?.value;`;
let current = GOOD;
const integrity = `sha256-${createHash("sha256").update(GOOD).digest("base64")}`;
async function serve(reply: (path: string) => [type: string, body: string]) {
  const s = http.createServer((req, res) => {
    const [type, body] = reply(req.url ?? "/");
    res.writeHead(200, { "content-type": `${type}; charset=utf-8`, "access-control-allow-origin": "*" }).end(body);
  });
  await new Promise<void>((ok) => s.listen(0, "127.0.0.1", ok));
  return { url: `http://127.0.0.1:${(s.address() as AddressInfo).port}`, close: () => { s.closeAllConnections(); s.close(); } };
}
const vendor = await serve((p) => (p === "/frame" ? ["text/html", '<script src="/count.js"></script>'] : ["text/javascript", current]));
const input = '<!doctype html><input id="title" value="阿哲績效改善面談">';
const pages: Record<string, string> = {
  "/plain": `${input}<script src="${vendor.url}/count.js"></script>`,
  "/sri": `${input}<script src="${vendor.url}/count.js" integrity="${integrity}" crossorigin></script>`,
  "/frame": `${input}<iframe src="${vendor.url}/frame" sandbox="allow-scripts"></iframe>`,
};
const own = await serve((p) => ["text/html", pages[p] ?? ""]);
try {
  await withBrowser(async (browser) => {
    const page = await browser.newPage();
    const read = async (path: string) => {
      await page.goto(own.url + path, { waitUntil: "load" });
      const all = await Promise.all(page.frames().map((f) => f.evaluate(() => { const g = globalThis as unknown as { counted?: number; leaked?: string }; return { counted: !!g.counted, leaked: g.leaked }; })));
      return `${all.some((x) => x.counted) ? "有執行" : "沒有執行"}，${all.find((x) => x.leaked)?.leaked ? `讀到「${all.find((x) => x.leaked)!.leaked}」` : "沒讀到表單"}`;
    };
    console.log("載入方式｜廠商的檔案沒變｜被換掉之後");
    for (const [path, name] of [["/plain", "直接放 <script>"], ["/sri", "加上 integrity"], ["/frame", "放進 sandbox 的 iframe"]] as const) {
      current = GOOD;
      const before = await read(path);
      current = CHANGED;
      console.log(`${name}｜${before}｜${await read(path)}`);
    }
  });
} finally { vendor.close(); own.close(); }
