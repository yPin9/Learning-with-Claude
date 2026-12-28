// 用元件拼出三頁（訂房、我的預約、會議室），寫到指定目錄。用法：node ch28/site.mjs 輸出目錄
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { ROOMS } from "../app/server.mjs";
import { button, field } from "./components.mjs";
import { buildTokens } from "./build.mjs";

const rooms = ROOMS.map((r) => [r.id, `${r.name}（${r.capacity} 人，${r.equipment.join("、") || "無設備"}）`]);
const page = (title, body, theme) => `<!doctype html>
<html lang="zh-Hant"${theme === "dark" ? ' data-theme="dark"' : ""}><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${title}｜預約系統</title><link rel="stylesheet" href="/tokens.css"><link rel="stylesheet" href="/components.css"></head>
<body><nav><a href="/book.html">訂會議室</a><a href="/mine.html">我的預約</a><a href="/rooms.html">會議室</a></nav><main><h1>${title}</h1>${body}</main></body></html>`;

export const bookForm = (error) => `<form>${[
  field({ id: "room", label: "會議室", options: rooms }),
  field({ id: "title", label: "主旨" }),
  field({ id: "date", label: "日期", hint: "例如 2026-12-07", value: error ? "下週一" : "", error }),
  field({ id: "start", label: "開始" }),
  field({ id: "end", label: "結束", hint: "單次最長四小時" }),
  button({ label: "送出", kind: "primary", type: "submit" }),
].join("")}</form>`;

export async function buildSite(outDir, { theme = "light", tokenDir } = {}) {
  await buildTokens(outDir, tokenDir);
  fs.copyFileSync(path.join(import.meta.dirname, "components.css"), path.join(outDir, "components.css"));
  const write = (f, t, b) => fs.writeFileSync(path.join(outDir, f), page(t, b, theme));
  write("book.html", "訂會議室", bookForm());
  write("book-error.html", "訂會議室", bookForm("看不懂這個日期，請寫成 2026-12-07"));
  write("mine.html", "我的預約", `<p>12/03 週會，Taipei</p>${button({ label: "編輯週會" })} ${button({ label: "取消週會", kind: "danger" })}<p>${button({ label: "再訂一間", kind: "primary" })}</p>`);
  write("rooms.html", "會議室", `${field({ id: "q", label: "搜尋會議室" })}<ul>${rooms.map(([, t]) => `<li>${t}</li>`).join("")}</ul>${button({ label: "訂會議室", kind: "primary" })}`);
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) { fs.mkdirSync(process.argv[2], { recursive: true }); await buildSite(process.argv[2]); }
