// 給檢查器自我測試用的第三種寫法：不用 React、不打包，字串樣板加一段內嵌程式。
// 停止打字 0.4 秒後，向伺服器要新的 HTML 換掉清單。每次請求換一個 nonce。
import { randomBytes } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import type { Open } from "../contract.ts";
import { countText, fits, parsePeople, toPublic, type PublicRoom } from "../hydrate/public.ts";

const CODES: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
const esc = (s: string | number): string => String(s).replace(/[&<>"']/g, (c) => CODES[c]!);
const css = fs.readFileSync(path.join(import.meta.dirname, "../style.css"), "utf8");
const day = (d: string) => `${Number(d.slice(5, 7))}月${Number(d.slice(8))}日（週${"日一二三四五六"[new Date(`${d}T00:00:00Z`).getUTCDay()]}）`;

const script = `
const box = document.querySelector("#people"); let asked;
async function apply() {
  asked?.abort(); asked = new AbortController();
  const url = "/rooms?" + new URLSearchParams(box.value ? { people: box.value } : {});
  try {
    const text = await (await fetch(url, { signal: asked.signal })).text();
    document.querySelector("#list").replaceWith(new DOMParser().parseFromString(text, "text/html").querySelector("#list"));
    history.replaceState(null, "", url);
  } catch (e) { if (e.name !== "AbortError") throw e; }
}
let timer; box.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(apply, 400); });`;

const card = (r: PublicRoom) => `<article data-room="${esc(r.id)}"><h2>${esc(r.name)}</h2>
<p>最多 ${r.capacity} 人${r.equipment.map((e) => `，有${esc(e)}`).join("")}</p>
<p>${esc(r.directions)}${r.mapUrl ? ` <a href="${esc(r.mapUrl)}">${esc(r.name)} 地圖</a>` : ""}</p>
<p>${r.busy.map(esc).join("、") || "今天沒有人用"}</p><p>${esc(r.note)}</p></article>`;

export const open: Open = async ({ load }) => ({
  publicDir: import.meta.dirname,
  async handler(req, res) {
    const url = new URL(req.url ?? "/", "http://localhost"), nonce = randomBytes(16).toString("base64");
    if (url.pathname !== "/rooms") return false;
    let listing;
    try { listing = toPublic(await load()); }
    catch { res.writeHead(503, { "content-type": "text/html; charset=utf-8", "retry-after": "60" }); res.end('<!doctype html><html lang="zh-Hant-TW"><title>維護中</title><h1>維護中，請稍後再來</h1></html>'); return true; }
    const people = parsePeople(url.searchParams.get("people")), rooms = listing.rooms.filter((r) => fits(r.capacity, people));
    res.writeHead(200, { "content-type": "text/html; charset=utf-8", "content-security-policy": `default-src 'none'; connect-src 'self'; script-src 'nonce-${nonce}'; style-src 'nonce-${nonce}'` });
    res.end(`<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><title>會議室</title><style nonce="${nonce}">${css}</style></head><body><main><h1>會議室</h1><p>${day(listing.today)}</p>
<form action="/rooms"><label>人數 <input id="people" name="people" value="${people ?? ""}"></label> <input type="submit" value="找"></form>
<div id="list"><output>${countText(rooms.length)}</output>${rooms.map(card).join("")}</div></main><script nonce="${nonce}">${script}</script></body></html>`);
    return true;
  },
});
