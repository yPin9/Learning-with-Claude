// AI 功能的四種畫面：提案、要你看一眼的提案、訂的時候被搶走、交給人接手。模型輸出是固定的假資料，不呼叫模型。
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium } from "playwright";
import { start, ROOMS } from "../app/server.mjs";
import { startBff } from "../ch27/bff.mjs";
import { describeDate } from "../ch14/public/parse.js";
import { toCheck } from "./check.mjs";

const roomOf = (name) => ROOMS.find((r) => r.name === name);
function card(sentence, out) {
  const r = roomOf(out.room), notes = toCheck(sentence, out, ROOMS);
  return [`你說：${sentence}`, `提案　${r.name}，${describeDate(out.date)} ${out.start}–${out.end}`, `　　　${r.capacity} 人，${r.equipment.join("、") || "無設備"}（系統資料）`,
    ...notes.map((n) => `請看　${n}`), `　　　[ 確認並訂下 ]  [ 修改 ]　還沒有訂`];
}
const print = (title, lines) => console.log(`── ${title}\n${lines.map((l) => "  " + l).join("\n")}`);

// 前兩張的輸出取自 ai_pm 的凍結資料（TC-001、TC-013）
const easy = ["12/10 早上 11 點到中午 12 點，Taipei，四個人對帳", { room: "Taipei", date: "2026-12-10", start: "11:00", end: "12:00", attendees: 4 }];
const hard = ["下週三首爾時間早上 10 點跟那邊連線一小時，我們這邊 3 個人", { room: "Taipei", date: "2026-12-09", start: "09:00", end: "10:00", attendees: 3 }];
print("一、每個值都對得回句子", card(...easy));
print("二、有地方要看一眼", card(...hard));

// 三：看提案的時候，Taipei 12/3 10:00 已經有人訂了。確認時後端照樣檢查，不會因為是 AI 提的就放行
const bff = await startBff();
const want = { room: "taipei", title: "客戶會議", date: "2026-12-03", start: "10:00", end: "11:00", people: 4 };
const res = await fetch(`${bff.url}/api/bookings`, { method: "POST", body: JSON.stringify(want) }), body = await res.json();
await bff.close();
print(`三、確認的那一刻才發現衝突（後端回 ${res.status}）`, [`沒有訂到：Taipei ${body.conflict.start}–${body.conflict.end} 已經有人訂了。`, ...body.alternatives.map((s) => `[ 改訂 ${ROOMS.find((r) => r.id === s.room).name} ${s.start}–${s.end} ]`), "[ 自己選時間 ]"]);

// 四：交給人接手。比較「帶著看懂的部分」和「丟回空白表單」
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ch15-"));
fs.cpSync(path.join(import.meta.dirname, "../ch14/public"), dir, { recursive: true });
fs.copyFileSync(path.join(import.meta.dirname, "handoff.js"), path.join(dir, "handoff.js"));
const html = fs.readFileSync(path.join(dir, "book.html"), "utf8");
fs.writeFileSync(path.join(dir, "book.html"), html.replace("</body>", '<script type="module" src="/handoff.js"></script>\n</body>'));
const srv = await start({ publicDir: dir, latency: 0 }), browser = await chromium.launch(), page = await browser.newPage();
const ask = "下週三要 Tokyo，8 個人，需要白板，開兩小時，議題是年度規劃";
const empty = () => page.locator("#f [name]").evaluateAll((e) => e.filter((x) => !x.value).map((x) => x.labels[0].textContent));

await page.goto(`${srv.url}/book.html?${new URLSearchParams({ ask, why: "你沒說幾點開始。", room: "tokyo", date: "2026-12-09", title: "年度規劃" })}`);
await page.waitForSelector("#handoff");
const left = await empty();
const focus = await page.evaluate(() => document.activeElement.labels?.[0]?.textContent);
print("四、交給人接手", [await page.textContent("#handoff"), `還要填 ${left.length} 欄：${left.join("、")}；焦點停在「${focus}」；日期下方寫著「${await page.textContent("#date-help")}」`]);
await page.keyboard.type("13:00"); await page.keyboard.press("Tab"); await page.keyboard.type("15:00"); await page.keyboard.press("Enter");
await page.waitForFunction(() => document.querySelector("#msg").classList.contains("ok") && !document.querySelector("#msg").textContent.includes("正在"));
console.log(`  補完按 Enter：${await page.textContent("#msg")}`);
await page.goto(`${srv.url}/book.html`);
console.log(`  對照：丟回空白表單要填 ${(await empty()).length} 欄，原句也不見了`);
await browser.close(); await srv.close(); fs.rmSync(dir, { recursive: true });
