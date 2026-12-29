// 中文很短。換成別的語言，同一顆按鈕會變多寬？導覽在窄手機上會不會撐破？（英、德文由作者翻譯，僅供量測）
import { chromium } from "playwright";
import { start } from "../app/server.mjs";

const WORDS = [["訂會議室", "Book a room", "Besprechungsraum buchen"], ["我的預約", "My bookings", "Meine Buchungen"], ["取消預約", "Cancel booking", "Buchung stornieren"], ["復原", "Undo", "Rückgängig machen"],
  ["請檢查日期和時間。", "Check the date and time.", "Überprüfen Sie Datum und Uhrzeit."]];
const srv = await start({ publicDir: "ch13/public", latency: 0 });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 320, height: 700 } });
await page.goto(srv.url + "/book.html");
const px = (s) => page.evaluate((t) => { const e = document.createElement("span"); e.style.whiteSpace = "nowrap"; e.textContent = t; document.body.append(e); const w = e.getBoundingClientRect().width; e.remove(); return w; }, s);
console.log("寬度（15px 字，中文＝1）");
for (const row of WORDS) { const [zh, en, de] = await Promise.all(row.map(px)); console.log(`  ${row[0]}  英 ${(en / zh).toFixed(1)}  德 ${(de / zh).toFixed(1)}  （${row[2]}）`); }

const german = ["Startseite", "Besprechungsraum buchen", "Meine Buchungen", "Besprechungsräume ansehen", "Tarif und Abrechnung"];
const wide = () => page.evaluate(() => document.documentElement.scrollWidth);
await page.locator("nav a").evaluateAll((e, t) => e.forEach((x, i) => { x.textContent = t[i]; }), german);
console.log(`導覽換成德文，320 px 寬的手機：內容寬 ${await wide()} px`);
await page.addStyleTag({ content: "nav { flex-wrap: nowrap !important; } nav a { white-space: nowrap; }" });
console.log(`  如果不准換行：${await wide()} px，要左右捲動`);

console.log("「有 N 欄要改」的 N 需要幾種句子？");
for (const lang of ["zh-TW", "en", "pl"]) console.log(`  ${lang}：${[1, 2, 5].map((n) => `${n}→${new Intl.PluralRules(lang).select(n)}`).join("、")}`);
await browser.close();
await srv.close();
