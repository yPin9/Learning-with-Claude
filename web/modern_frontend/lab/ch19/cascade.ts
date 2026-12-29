// 每題兩條規則搶同一個屬性，問瀏覽器誰贏。答案先寫死在 expect，猜錯就變紅。
import { check, finish } from "../tools/check.ts";
import { serve } from "../ch02/serve.ts";

type Case = { title: string; css: string; html?: string; expect: "red" | "blue"; by: string };
const X = '<p id="t" class="t">字</p>';
export const CASES: Case[] = [
  { title: "class 屬性裡的先後", css: ".a { color: red } .b { color: blue }", html: '<p id="t" class="b a">字</p>', expect: "blue", by: "樣式表裡的順序" },
  { title: "兩個 class 對一個 class", css: ".t.t { color: red } .t { color: blue }", expect: "red", by: "特異性" },
  { title: "父層的 id 對自己的星號", css: "#p { color: red } * { color: blue }", html: '<div id="p"><p id="t">字</p></div>', expect: "blue", by: "繼承來的不參加比賽" },
  { title: ":where() 包住 id", css: ":where(#t) { color: red } p { color: blue }", expect: "blue", by: "特異性（:where 算 0）" },
  { title: "巢狀的外層是清單", css: "#none, .card { .t { color: red } } .card .t.t { color: blue }", html: `<div class="card">${X}</div>`, expect: "red", by: "特異性（& 取清單裡最高的）" },
  { title: "layer 裡的 id 對沒有 layer 的標籤", css: "@layer base { #t { color: red } } p { color: blue }", expect: "blue", by: "layer" },
  { title: "layer 的名單先寫好，內容倒著寫", css: "@layer base, page; @layer page { p { color: blue } } @layer base { #t { color: red } }", expect: "blue", by: "layer" },
  { title: "兩邊都加 !important", css: "@layer base { p { color: red !important } } #t { color: blue !important }", expect: "red", by: "layer（!important 時順序相反）" },
  { title: "style 屬性對 id", css: "#t { color: red }", html: '<p id="t" style="color: blue">字</p>', expect: "blue", by: "style 屬性" },
  { title: "@scope，淺色裡面包深色", css: "@scope (.dark) { .t { color: red } } @scope (.light) { .t { color: blue } }", html: `<div class="light"><div class="dark">${X}</div></div>`, expect: "red", by: "離 scope 根比較近" },
  { title: "同一題改用後代選擇器", css: ".dark .t { color: red } .light .t { color: blue }", html: `<div class="light"><div class="dark">${X}</div></div>`, expect: "blue", by: "樣式表裡的順序" },
];
const NAMES: Record<string, string> = { "rgb(255, 0, 0)": "red", "rgb(0, 0, 255)": "blue" };

let right = 0;
await serve({ "index.html": "<!doctype html><title>t</title>" }, async (browser, url) => {
  const page = await browser.newPage();
  await page.goto(url);
  for (const c of CASES) {
    await page.setContent(`<!doctype html><style>${c.css}</style>${c.html ?? X}`);
    const got = NAMES[await page.locator("#t").evaluate((el) => getComputedStyle(el).color)] ?? "都不是";
    if (got === c.expect) right++;
    console.log(`${got.padEnd(4)}  ${c.title}\n      ${c.css}\n      決定勝負的是：${c.by}`);
  }
});
check(`${CASES.length} 題的答案都和瀏覽器一致`, right === CASES.length, `${right} 題`);
finish();
