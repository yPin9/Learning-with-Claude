// 同樣 300 ms 的工作，四種安排方式，使用者的感受差多少？版面都用修正版，只換搜尋的程式。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium } from "playwright";
import { measure } from "./measure.mjs";

const SHARED = `
const list = document.querySelector("#list"), q = document.querySelector("#q"), names = ["taipei", "tokyo", "seoul"];
let cards = [];
const show = (word) => { cards.forEach((c, i) => { c.hidden = !names[i].includes(word); }); if (cards.filter((c) => !c.hidden).length === 1) window.foundAt ??= performance.now(); };
const work = (ms) => { const end = performance.now() + ms; while (performance.now() < end); };
const pause = () => scheduler.yield?.() ?? new Promise((r) => setTimeout(r));
q.addEventListener("keydown", () => { window.lastKey = event.timeStamp; window.foundAt = undefined; }, true);
fetch("/api/rooms").then((r) => r.json()).then((rooms) => { cards = rooms.map((r) => { const c = document.createElement("div"); c.className = "card"; c.innerHTML = '<img width="640" height="240" src="/img/' + r.id + '.svg">'; return c; }); list.replaceChildren(...cards); ready?.(); });
`;
const WAYS = {
  "每鍵都做（原版）": `const ready = null; q.addEventListener("input", () => { work(300); show(q.value); });`,
  "停 200 ms 才做": `const ready = null; let t; q.addEventListener("input", () => { clearTimeout(t); t = setTimeout(() => { work(300); show(q.value); }, 200); });`,
  "切段，新的取消舊的": `const ready = null; let turn = 0; q.addEventListener("input", async () => { const me = ++turn; for (let i = 0; i < 30; i++) { await pause(); if (me !== turn) return; work(10); } show(q.value); });`,
  "先做好索引": `const ready = async () => { for (let i = 0; i < 30; i++) { work(10); await pause(); } q.addEventListener("input", () => show(q.value)); };`,
};
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ch30-"));
const browser = await chromium.launch();
console.log("做法｜INP：一口氣打（間隔 120 ms）｜INP：邊想邊打（間隔 250 ms）｜最後一鍵到正確結果");
for (const [name, code] of Object.entries(WAYS)) {
  const dir = path.join(tmp, String(Object.keys(WAYS).indexOf(name)));
  fs.cpSync("ch30/public", dir, { recursive: true });
  fs.writeFileSync(path.join(dir, "rooms.js"), SHARED + code);
  const [fast, slow] = await Promise.all([120, 250].map((gap) => measure(browser, dir, { keys: "tokyo", gap, settle: 700, after: (p) => p.evaluate(() => window.foundAt - window.lastKey) })));
  console.log(`${name}｜${Math.round(fast.inp)} ms｜${Math.round(slow.inp)} ms｜${Math.round(fast.extra)} ms`);
}
await browser.close();
fs.rmSync(tmp, { recursive: true, force: true });
