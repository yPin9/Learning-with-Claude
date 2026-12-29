// 同一份順序題在瀏覽器與 Node 各跑一次，再加上兩題只有其中一邊才有的。
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { execFileSync } from "node:child_process";
import { serve } from "../ch02/serve.ts";

const quiz = fs.readFileSync(path.join(import.meta.dirname, "quiz.js"), "utf8");
const short = (l: string[]) => l.map((s) => s.slice(0, 1)).join(" → ");

const inNode: string[] = [];
vm.runInThisContext(`(log) => {${quiz}}`)((s: string) => inNode.push(s));
await new Promise((r) => setTimeout(r, 20));

let inBrowser: string[] = [];
const extra: Record<string, string[]> = {};
await serve({
  "quiz.js": quiz,
  "index.html": `<!doctype html><meta charset="utf-8"><title>t</title><script>const lines = []; const log = (s) => lines.push(s);</script><script src="/quiz.js"></script><button id="b">按</button>`,
}, async (browser, url) => {
  const page = await browser.newPage();
  await page.goto(url);
  await page.waitForTimeout(50);
  inBrowser = await page.evaluate("lines");
  // 同一顆按鈕掛兩個監聽器，各自排一個微任務。
  await page.evaluate(`
    lines.length = 0;
    for (const name of ["甲", "乙"]) document.querySelector("#b").addEventListener("click", () => {
      log(name); Promise.resolve().then(() => log(name + "的微任務"));
    });`);
  await page.click("#b");
  extra["使用者真的點按鈕"] = await page.evaluate("lines");
  extra["程式呼叫 b.click()"] = await page.evaluate("(async () => { lines.length = 0; document.querySelector('#b').click(); await null; return lines; })()");
  // 讓出之後，誰先回來：我的下半段，還是早就在排隊的別人？
  const race = (how: string) => page.evaluate(`(async () => {
    lines.length = 0;
    setTimeout(() => log("別人的任務"));
    log("我的上半段");
    await ${how};
    log("我的下半段");
    await new Promise((r) => setTimeout(r, 20));
    return lines;
  })()`) as Promise<string[]>;
  extra["用 setTimeout 讓出"] = await race("new Promise((r) => setTimeout(r))");
  extra["用 scheduler.yield 讓出"] = await race("scheduler.yield()");
});
if (inBrowser.length !== 8 || inNode.length !== 8) throw new Error("沒有收到全部 8 行，量測無效");
for (const l of inBrowser) console.log(l);
console.log(`瀏覽器 ${short(inBrowser)}`);
console.log(`Node   ${short(inNode)}`);
for (const [k, v] of Object.entries(extra)) console.log(`${k}：${v.join(" → ")}`);
// nextTick 是 Node 特有的，而且在 CommonJS 與 ES 模組的最外層，順序相反。
const tick = `Promise.resolve().then(() => console.log("微任務")); process.nextTick(() => console.log("nextTick"));`;
for (const type of ["commonjs", "module"]) {
  const out = execFileSync(process.execPath, [`--input-type=${type}`, "-e", tick], { encoding: "utf8" });
  console.log(`Node ${type}：${out.trim().split("\n").join(" → ")}`);
}
