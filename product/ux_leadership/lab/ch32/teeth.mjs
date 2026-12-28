// 檢查有沒有牙齒：把 ch32/public 各弄壞一處，看四種檢查誰發現。用法：node ch32/teeth.mjs
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium } from "playwright";
import { start } from "../app/server.mjs";
import { STATES, visit, axe, suspects, tree, orphanErrors } from "./lib.mjs";
import { saved, diff } from "./tree.mjs";
import { walk } from "./walk.mjs";

const FAKE = '<div class="select" id="room" onclick="this.classList.toggle(\'open\')"><span>請選擇</span></div>';
const BREAK = { // 名稱：[檔案, 找什麼, 換成什麼]
  "沒有弄壞（對照）": null,
  "圖片拿掉 alt": ["rooms.js", 'img.alt = "";', ""],
  "alt 填檔名": ["rooms.js", 'img.alt = "";', "img.alt = `${r.id}.svg`;"],
  "label 換成 placeholder": ["rooms.html", '<label for="q">用名稱找會議室</label>\n  <input', '<input placeholder="用名稱找會議室"'],
  "選單改用 <div> 自製": ["book.html", /<select[\s\S]*?<\/select>/, FAKE],
  "拿掉焦點框": ["style.css", /$/, "\n:focus-visible { outline: none; }\n"],
  "底部加一條固定橫幅": ["style.css", /$/, "\nbody::after { content: ''; position: fixed; inset: auto 0 0 0; height: 200px; background: #fff3cd; }\n"],
  "訊息拿掉 role=status": ["book.html", ' role="status"', ""],
  "錯誤不再綁到欄位": ["book.html", ' aria-describedby="date-help date-err"', ""],
  "Tab 被攔下來": ["book.js", "const read =", 'document.querySelector("#title").addEventListener("keydown", (e) => { if (e.key === "Tab") e.preventDefault(); });\nconst read ='],
  "說明文字改淡灰": ["style.css", "color: #595959", "color: #b0b0b0"],
  "每按一鍵就播報一次": ["rooms.js", "}, 500);", "}, 0);"],
  "兩顆按鈕的字對調": ["messages.js", 'cancel: "取消預約", undo: "復原"', 'cancel: "復原", undo: "取消預約"'],
};
const browser = await chromium.launch(), tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ch32-"));

async function one([name, edit], i) {
  const dir = path.join(tmp, String(i)); fs.cpSync("ch32/public", dir, { recursive: true });
  if (edit) { const f = path.join(dir, edit[0]), t = fs.readFileSync(f, "utf8"), u = t.replace(edit[1], edit[2]); if (t === u) throw new Error(`沒有改到：${name}`); fs.writeFileSync(f, u); }
  const srv = await start({ publicDir: dir, latency: 0 }), page = await browser.newPage(), hit = { axe: {}, look: 0, tree: 0, orphan: [] };
  for (const s of Object.keys(STATES)) {
    await visit(page, srv.url, s);
    if (diff(saved(s), await tree(page)).length) hit.tree++; // 先讀樹再注入 axe
    hit.orphan.push(...(await orphanErrors(page)));
    const x = await suspects(page); hit.look += x.fake + x.nolabel;
    for (const v of await axe(page)) hit.axe[v.id] = (hit.axe[v.id] ?? 0) + v.n;
  }
  const w = await walk(page, srv.url);
  await page.close(); await srv.close();
  return { name, ...hit, walk: w };
}
const jobs = Object.entries(BREAK).map((e, i) => one(e, i)), out = await Promise.all(jobs);
const base = JSON.stringify(out[0].axe), mark = (x) => (x ? "抓到" : "—");
console.log(`對照組的 axe：${base}（已知的對比問題，不算新的）`);
console.log("弄壞什麼｜axe｜補充掃描｜鍵盤走完｜樹快照");
for (const r of out) console.log(`${r.name}｜${mark(JSON.stringify(r.axe) !== base)}｜${mark(r.look)}｜${mark(!r.walk.ok)}｜${mark(r.tree)}`);
console.log("[鍵盤那一欄說了什麼]");
for (const r of out) if (!r.walk.ok) console.log(`  ${r.name}：${r.walk.why || r.walk.bad.slice(0, 2).join("；")}`);
console.log("[四種都沒抓到的] 補一條規則：標成有錯的欄位，要接得到錯誤文字");
for (const r of out.slice(1)) if (JSON.stringify(r.axe) === base && !r.look && r.walk.ok && !r.tree) console.log(`  ${r.name}：${r.orphan.length ? `抓到，${r.orphan.join("、")} 欄` : "還是沒抓到"}`);
if (out[0].orphan.length) throw new Error("新規則誤報了對照組");
await browser.close(); fs.rmSync(tmp, { recursive: true });
