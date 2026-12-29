// 選會議室的那一刻，畫面提供了多少需要的事實？
import { chromium } from "playwright";
import { start, ROOMS } from "../app/server.mjs";

const srv = await start();
const browser = await chromium.launch();
const page = await browser.newPage();
const facts = ROOMS.flatMap((r) => [[r.name, `${r.capacity} 人`], [r.name, r.equipment.join("、") || "無設備"]]);

async function look(label) {
  await page.click("#room");
  const li = await page.locator("#room li").allTextContents();
  const seen = facts.filter(([n, f]) => li.some((t) => t.includes(n) && t.includes(f))).length;
  console.log(`[${label}] 選單：${li.join("｜")}`);
  console.log(`  做決定要用的事實 ${facts.length} 個，畫面上看得到 ${seen} 個，要靠記憶 ${facts.length - seen} 個`);
}
await page.goto(srv.url + "/book.html");
await look("現行版");
await page.goto(srv.url + "/book.html");
await page.addScriptTag({ path: "ch08/room-options.js", type: "module" });
await page.waitForFunction(() => document.querySelector("#room li").textContent.includes("人"));
await look("加上容量與設備");
await browser.close();
await srv.close();
