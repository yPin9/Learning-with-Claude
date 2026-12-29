// 同一頁「會議室清單＋搜尋框」用四種方式產生，在同一個慢速網路下量：何時看得到內容、何時搜尋框有反應、JS 掛掉剩什麼。
// 沒有用任何框架，只模擬「誰產生 HTML、送多少 JS」這兩件事。
import http from "node:http";
import { randomBytes } from "node:crypto";
import { chromium } from "playwright";
import { ROOMS } from "../app/server.mjs";

const RTT = 150;                                                  // 假設：每個請求 150 ms，由 server 端延遲（連整頁導覽也算到）
const NET = { offline: false, latency: 0, downloadThroughput: 1.6e6 / 8, uploadThroughput: 750e3 / 8 }; // 下載 1.6 Mbps
const DATA_MS = 200;                                              // 假設：後端查會議室要 200 ms
const pad = (kb) => `/*${randomBytes(kb * 512).toString("hex")}*/`; // 隨機位元組充當套件，沒有壓縮
const BIG = 300, SMALL = 10;                                      // 假設：整包框架 300 KB、一座島 10 KB
const cards = ROOMS.map((r) => `<li>${r.name} ${r.capacity} 人</li>`).join("");
const wire = `const q=document.querySelector("#q");q.addEventListener("input",()=>{for(const li of document.querySelectorAll("li"))li.hidden=!li.textContent.toLowerCase().includes(q.value.toLowerCase())});window.ready=performance.now();`;
const shell = (body, js) => `<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><title>會議室</title><link rel="icon" href="data:,"><body>${body}${js ? `<script src="/${js}"></script>` : ""}`;
const page_ = `<input id="q" aria-label="搜尋會議室"><ul>${cards}</ul>`;

const HTML = {
  "/csr": [0, shell(`<div id="app"></div>`, "csr.js")],
  "/ssr": [DATA_MS, shell(page_, "full.js")],
  "/island": [DATA_MS, shell(page_, "island.js")],
  "/plain": [DATA_MS, shell(`<form><input id="q" name="q" aria-label="搜尋會議室"><button>搜尋</button></form><ul>${cards}</ul>`)],
};
const JS = {
  "/csr.js": pad(BIG) + `fetch("/data").then(r=>r.json()).then(rs=>{document.querySelector("#app").innerHTML='<input id="q" aria-label="搜尋會議室"><ul>'+rs.map(r=>"<li>"+r.name+" "+r.capacity+" 人</li>").join("")+"</ul>";${wire}})`,
  "/full.js": pad(BIG) + wire,
  "/island.js": pad(SMALL) + wire,
};
const server = http.createServer((req, res) => {
  const p = req.url.split("?")[0];
  const send = (type, body, wait = 0) => setTimeout(() => { res.writeHead(200, { "content-type": type }); res.end(body); }, RTT + wait);
  if (HTML[p]) return send("text/html; charset=utf-8", HTML[p][1], HTML[p][0]);
  if (JS[p]) return send("text/javascript; charset=utf-8", JS[p]);
  if (p === "/data") return send("application/json; charset=utf-8", JSON.stringify(ROOMS), DATA_MS);
  res.writeHead(404); res.end();
});
await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
const base = `http://127.0.0.1:${server.address().port}`;
const browser = await chromium.launch();
const NAMES = { "/csr": "CSR 瀏覽器產生", "/ssr": "SSR＋整頁 hydration", "/island": "SSR＋一座島", "/plain": "SSR，不送 JS" };

async function measure(p) {
  const ctx = await browser.newContext(), page = await ctx.newPage();
  const cdp = await ctx.newCDPSession(page);
  await cdp.send("Network.enable");
  await cdp.send("Network.emulateNetworkConditions", NET);
  await page.addInitScript(() => { const t = setInterval(() => { if (document.querySelector("li")) { window.seen = performance.now(); clearInterval(t); } }, 10); });
  await page.goto(base + p, { waitUntil: "commit" });
  await page.waitForFunction(() => window.seen);
  const early = p === "/ssr" || p === "/island";
  if (early) await page.fill("#q", "tokyo"); // 看得到就立刻打字，這時 JS 還沒到
  if (p !== "/plain") await page.waitForFunction(() => window.ready);
  const typed = early ? ((await page.locator("li:visible").count()) === 1 ? "有篩選" : "被漏接") : "—";
  const [seen, ready] = await page.evaluate(() => [window.seen, window.ready]);
  await ctx.close();
  const c2 = await browser.newContext(), p2 = await c2.newPage();
  await p2.route("**/*.js", (r) => r.abort());
  await p2.goto(base + p);
  await p2.waitForTimeout(700);
  const n = await p2.locator("li").count();
  await c2.close();
  return { seen, ready, typed, n };
}
console.log("方式｜看得到清單｜搜尋有反應｜中間的空窗｜JS 到之前打的字｜JS 載入失敗時");
const sec = (x) => `${(x / 1000).toFixed(1)} 秒`;
for (const p of Object.keys(HTML)) {
  const r = await measure(p);
  const plain = p === "/plain";
  console.log([NAMES[p], sec(r.seen), plain ? "按鈕送出" : sec(r.ready), plain ? "—" : sec(Math.max(0, r.ready - r.seen)), r.typed, r.n ? `${r.n} 間都在` : "空白頁"].join("｜"));
}
await browser.close();
server.close();
