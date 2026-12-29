// 站在新舊前面的門口：這一頁給誰看新版，由旗標決定。後端只有一個，所以兩版看到同一份資料。
import { createHash } from "node:crypto";
import fs from "node:fs";
import http from "node:http";
import type { AddressInfo } from "node:net";
import path from "node:path";

export type Flags = { newBookingForm: number }; // 百分比；真實系統放在設定服務，改了不用部署
/** 同一個人每次都落在同一格，所以放大比例時，已經看到新版的人不會被換回去。 */
export const bucket = (user: string) => createHash("sha256").update(`newBookingForm:${user}`).digest().readUInt32BE(0) % 100;
const MOVED = new Set(["/book.html", "/island.js"]); // 已經搬過去的網址

export async function front(opts: { legacy: string; next: string; flags: Flags }) {
  const server = http.createServer(async (req, res) => {
    const url = req.url ?? "/", user = /(?:^|; )user=(\w+)/.exec(req.headers.cookie ?? "")?.[1] ?? "";
    if (MOVED.has(url) && bucket(user) < opts.flags.newBookingForm) {
      res.writeHead(200, { "content-type": url.endsWith(".js") ? "text/javascript" : "text/html; charset=utf-8", "cache-control": "no-store" });
      return void res.end(fs.readFileSync(path.join(opts.next, url)));
    }
    let body = "";
    for await (const c of req) body += c;
    const r = await fetch(opts.legacy + url, { method: req.method ?? "GET", headers: { "content-type": req.headers["content-type"] ?? "text/plain" }, ...(body ? { body } : {}) });
    res.writeHead(r.status, { "content-type": r.headers.get("content-type") ?? "text/plain", "cache-control": "no-store" });
    res.end(Buffer.from(await r.arrayBuffer()));
  });
  await new Promise<void>((ok) => { server.listen(0, "127.0.0.1", ok); });
  return { url: `http://127.0.0.1:${(server.address() as AddressInfo).port}`, close: () => new Promise<void>((r) => { server.closeAllConnections(); server.close(() => r()); }) };
}
