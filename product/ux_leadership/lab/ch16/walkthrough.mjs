// 認知走查的素材：每一步把「使用者這時看得到什麼」和「做對之後畫面變了什麼」印出來，判斷留給人。
import { chromium } from "playwright";
import { start } from "../app/server.mjs";
const srv = await start({ latency: 0 });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1000, height: 700 } });
const seen = (sel) => page.locator(sel).evaluateAll((e) => e.filter((x) => x.checkVisibility()).map((x) => (x.classList.contains("menu") ? x.firstChild.textContent : x.textContent).trim()).filter(Boolean).join("、"));
const text = async () => (await page.locator("main").innerText()).replace(/\s+/g, " ").trim();

console.log("任務：取消星期五下午的「設計評審」。使用者：到職第一週，沒有用過這個系統");
await page.goto(srv.url + "/");
console.log(`步驟 1  打開首頁\n  看得到：${await text()}\n  導覽列：${await seen("nav a, nav .menu")}`);
await page.hover("nav .menu >> nth=1");
console.log(`步驟 2  滑到「作業」\n  多出來：${await seen("nav .sub a")}`);
await page.click('a[href="/mine.html"]');
await page.waitForSelector("#rows tr");
const row = page.locator("#rows tr", { hasText: "設計評審" });
console.log(`步驟 3  點「個人單據」\n  標題：${await page.textContent("h1")}\n  那一列：${(await row.innerText()).replace(/\s+/g, " ")}`);
const before = await page.locator("#rows tr").count();
await row.locator("button").nth(1).click();
await page.waitForFunction((n) => document.querySelectorAll("#rows tr").length < n, before);
console.log(`步驟 4  按「✕」\n  清單：${before} 列 → ${await page.locator("#rows tr").count()} 列\n  出現「取消」兩個字：${(await text()).includes("取消") ? "有" : "沒有"}；可以復原：${(await text()).includes("復原") ? "有" : "沒有"}`);
await browser.close();
await srv.close();
