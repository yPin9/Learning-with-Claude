// 前端已經擋住連按（Ch 12），這裡製造它擋不住的情況：回應遺失、重新整理、離線。用法：node ch31/resend.mjs [自己的前端目錄]
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { chromium } from "playwright";
import { startIdem } from "./idem.mjs";

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ch31-"));
fs.cpSync("ch30/public", tmp, { recursive: true });
fs.cpSync(process.argv[2] ?? "ch31/public", tmp, { recursive: true });
const browser = await chromium.launch();
const fill = async (page, room = "taipei") => {
  await page.selectOption("#room", room);
  for (const [k, v] of Object.entries({ title: "客戶會議", date: "12/7", start: "10:00", end: "11:00" })) await page.fill(`[name=${k}]`, v);
};
// 畫面上最具體的一句：欄位旁的錯誤優先，其次是總結訊息
const screen = (page) => page.evaluate(() => [...document.querySelectorAll(".err")].map((e) => e.textContent).find(Boolean) ?? document.querySelector("#msg").textContent);
const settled = (page) => page.waitForFunction(() => document.querySelector("#submit").getAttribute("aria-disabled") !== "true" && (document.querySelector("#msg").textContent || document.querySelector(".err:not(:empty)")), null, { timeout: 15000 });

async function scene(name, publicDir, useKeys, steps) {
  const srv = await startIdem({ publicDir, useKeys, latency: 300 });
  const context = await browser.newContext(), page = await context.newPage();
  await page.goto(srv.url + "/book.html");
  const lines = [];
  const note = async (what) => { await settled(page); lines.push(`  ${what}：「${await screen(page)}」`); };
  await steps({ page, srv, context, note });
  const got = (await srv.list("?date=2026-12-07")).map((b) => b.room).join("、") || "沒有";
  console.log(`${name}\n${lines.join("\n")}\n  後端收到 ${srv.posts.length} 個請求，實際訂到：${got}`);
  await context.close();
  await srv.close();
}
const OLD = ["ch30/public", false], NEW = [tmp, true];

const lostOnce = async ({ page, srv, note }) => { srv.lose = 1; await fill(page); await page.click("#submit"); await note("只按一次"); };
await scene("[沒有鍵] 回應遺失一次，使用者照畫面的建議換會議室", ...OLD, async (s) => { await lostOnce(s); await s.page.selectOption("#room", "seoul"); await s.page.click("#submit"); await s.note("換成 Seoul 再送"); });
await scene("[有鍵] 回應遺失一次", ...NEW, lostOnce);
await scene("[沒有鍵] 斷線一陣子，重新整理後重填", ...OLD, async ({ page, srv, note }) => { srv.lose = Infinity; await fill(page); await page.click("#submit"); await note(`按一次（navigator.onLine＝${await page.evaluate(() => navigator.onLine)}）`); srv.lose = 0; await page.reload(); await fill(page); await page.click("#submit"); await note("重填再送"); });
await scene("[有鍵] 斷線一陣子，途中重新整理", ...NEW, async ({ page, srv, note }) => { srv.lose = Infinity; await fill(page); await page.click("#submit"); await page.waitForFunction(() => document.querySelector("#msg").textContent.includes("確認")); srv.lose = 0; await page.reload(); await note("什麼都沒重填"); });
await scene("[有鍵] 送出時離線，一秒後恢復", ...NEW, async ({ page, context, note }) => { await fill(page); await context.setOffline(true); await page.click("#submit"); await page.waitForTimeout(1000); await context.setOffline(false); await note("恢復連線"); });
await scene("[有鍵] 離線送出，隔了十分鐘才回到這一頁", ...NEW, async ({ page, context, note }) => { await fill(page); await context.setOffline(true); await page.click("#submit"); await page.waitForTimeout(200); await page.evaluate(() => { const j = JSON.parse(sessionStorage.getItem("booking-pending")); j.at -= 10 * 60_000; sessionStorage.setItem("booking-pending", JSON.stringify(j)); }); await context.setOffline(false); await page.reload(); await note("回到頁面"); });
await browser.close();
fs.rmSync(tmp, { recursive: true, force: true });
