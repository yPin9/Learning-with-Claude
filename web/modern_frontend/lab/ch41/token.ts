// 登入憑證放 localStorage 或 HttpOnly cookie，頁面被注入程式之後各會失去什麼。
import { randomBytes } from "node:crypto";
import http, { type IncomingMessage } from "node:http";
import type { AddressInfo } from "node:net";
import { withBrowser } from "../tools/stage.ts";

const TOKEN = randomBytes(8).toString("hex");
const hasToken = (req: IncomingMessage) => req.headers.authorization === `Bearer ${TOKEN}` || (req.headers.cookie ?? "").includes(`session=${TOKEN}`);
const server = http.createServer((req, res) => {
  if (req.url === "/login") return void res.writeHead(200, { "content-type": "text/html", "set-cookie": `session=${TOKEN}; HttpOnly; SameSite=Lax; Path=/` }).end(`<script>localStorage.setItem("token", "${TOKEN}")</script>`);
  if (req.url === "/api/me") return void res.writeHead(hasToken(req) ? 200 : 401).end();
  res.writeHead(200, { "content-type": "text/html" }).end("<!doctype html>");
});
await new Promise<void>((ok) => server.listen(0, "127.0.0.1", ok));
const url = `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
try {
  await withBrowser(async (browser) => {
    const page = await browser.newPage();
    await page.goto(`${url}/login`);
    // 以下在頁面裡執行，等於注入成功的程式能做的事
    const got = await page.evaluate(async (t) => ({
      local: localStorage.getItem("token") === t, cookie: document.cookie.includes(t), // 讀得到嗎
      asUser: (await fetch("/api/me")).status, // 不必讀到，瀏覽器會自動附上 cookie
    }), TOKEN);
    const elsewhere = async (headers: HeadersInit) => (await fetch(`${url}/api/me`, { headers })).status; // 攻擊者自己的電腦
    console.log("憑證放在｜注入的程式讀得到｜帶到別台電腦用｜在受害者的頁面裡冒用");
    const viaLocal = await page.evaluate(async () => (await fetch("/api/me", { credentials: "omit", headers: { authorization: `Bearer ${localStorage.getItem("token")}` } })).status);
    console.log(`localStorage｜${got.local ? "是" : "否"}｜${await elsewhere({ authorization: `Bearer ${TOKEN}` }) === 200 ? "可以" : "不行"}｜${viaLocal === 200 ? "可以" : "不行"}`);
    console.log(`HttpOnly cookie｜${got.cookie ? "是" : "否"}｜${await elsewhere({}) === 200 ? "可以" : "不行（拿不到值）"}｜${got.asUser === 200 ? "可以" : "不行"}`);
  });
} finally { server.closeAllConnections(); server.close(); }
