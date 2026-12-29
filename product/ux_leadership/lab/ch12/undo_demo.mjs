// 兩種做「復原」的方法：先刪再重建，或延後送出。各讓別人來搶一次。
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const srv = await start({ publicDir: "ch12/public", latency: 0 });
const api = async (method, path, body) => { const r = await fetch(srv.url + path, { method, body: body && JSON.stringify(body) }); return [r.status, await r.json()]; };
const mine = async () => (await api("GET", "/api/bookings?room=taipei&date=2026-12-03"))[1].map((b) => `#${b.id} ${b.title}（${b.owner}）`).join("、") || "（空的）";
const rival = { room: "taipei", title: "別人的會", date: "2026-12-03", start: "10:00", end: "11:00", owner: "bob" };

console.log("A 先刪再重建");
const [, old] = await api("DELETE", "/api/bookings/1?user=alice");
const [, again] = await api("POST", "/api/bookings", old);
console.log(`  沒人搶：重建成功，但編號 #${old.id} → #${again.id}，存在別處的連結會失效`);
await api("DELETE", `/api/bookings/${again.id}?user=alice`);
await api("POST", "/api/bookings", rival);
const [st] = await api("POST", "/api/bookings", old);
console.log(`  有人搶：重建回 ${st}，時段現在是 ${await mine()}`);

console.log("B 延後送出（ch12/public 的做法）");
await api("POST", "/api/reset");
const browser = await chromium.launch();
const page = await browser.newPage();
await page.clock.install(); // 假時鐘：不用真的等 10 秒
await page.goto(srv.url + "/mine.html");
const btn = page.locator("#rows tr").first().locator("button");
await btn.click(); await page.mouse.move(0, 0); await page.evaluate(() => document.activeElement.blur());
await page.clock.runFor(9_000);
const [st2] = await api("POST", "/api/bookings", rival);
console.log(`  第 9 秒有人搶：對方得到 ${st2}，時段還是 ${await mine()}`);
await btn.click(); await page.clock.runFor(60_000);
console.log(`  按復原，再過一分鐘：${await mine()}`);
await btn.click(); await page.mouse.move(0, 0); await page.evaluate(() => document.activeElement.blur());
const gone = page.waitForResponse((r) => r.request().method() === "DELETE");
await page.clock.runFor(11_000); await gone;
console.log(`  再取消，過 11 秒：${await mine()}`);
await page.goto(srv.url + "/mine.html"); await api("POST", "/api/reset"); await page.reload(); await btn.waitFor();
await btn.focus(); await page.keyboard.press("Enter"); await page.clock.runFor(35_000);
console.log(`  用鍵盤取消，焦點停在「復原」上 35 秒：按鈕還是「${await btn.textContent()}」，${await mine()}`);
const slow = page.waitForResponse((r) => r.request().method() === "DELETE");
await page.clock.runFor(30_000); await slow;
console.log(`  停滿一分鐘：${await mine()}`);
await browser.close();
await srv.close();
