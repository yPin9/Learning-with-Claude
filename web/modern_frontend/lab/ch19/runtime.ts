// 執行期插入規則，讓瀏覽器多算幾次樣式？數次數與重算的元素數。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { serve } from "../ch02/serve.ts";
import { trace, type Span } from "../tools/trace.ts";

const recalcs = (spans: Span[]) => {
  const all = spans.filter((s) => s.name === "UpdateLayoutTree");
  if (!all.length) throw new Error("沒有錄到樣式重算，這次量測無效");
  return { times: all.length, each: all.reduce((n, s) => n + s.dur, 0) / all.length };
};
const built = await buildApp({ root: "ch19" });
const opened: Record<string, number> = {}, rules: Record<string, number> = {};
try {
  for (const [how, label] of [["now", "渲染時插入"], ["hook", "useInsertionEffect"], ["native", "React 的 <style precedence>"], ["static", "靜態 CSS＋style"]] as const) {
    await stage({ built, open: `/?how=${how}` }, async ({ page }) => {
      const count = () => page.evaluate(() => [...document.styleSheets].reduce((n, s) => n + s.cssRules.length, 0));
      const before = await count();
      await page.evaluate(async () => {
        const input = document.querySelector<HTMLInputElement>("input")!, set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!.set!;
        for (let v = 101; v <= 160; v++) { set.call(input, String(v)); input.dispatchEvent(new Event("input", { bubbles: true })); await new Promise(requestAnimationFrame); }
      });
      rules[how] = (await count()) - before;
      const a = recalcs(await trace(page, async () => {
        await page.getByRole("button", { name: "打開" }).dispatchEvent("click");
        await page.locator("#many i").first().waitFor({ state: "attached" });
        await page.waitForTimeout(100);
      }));
      opened[how] = a.times;
      console.log(`${label}\n  打開 200 列：樣式重算${a.times > 5 ? "超過 5 次" : ` ${a.times} 次`}\n  拖動滑桿 60 步：樣式表多出 ${rules[how]} 條規則`);
    });
  }
} finally { built.cleanup(); }

console.log("-- 只有一個元素要變色，重算一次樣式花多久");
const ratio: number[] = [];
for (const rows of [100, 2000, 20000]) {
  const html = `<!doctype html><title>t</title><style id="s"></style>${"<p><b>字</b></p>".repeat(rows)}`;
  await serve({ "index.html": html }, async (browser, url) => {
    const cost: number[] = [];
    for (const way of ["rule", "style"]) {
      const page = await browser.newPage();
      await page.goto(url);
      await page.waitForTimeout(200);
      cost.push(recalcs(await trace(page, () => page.evaluate(async (way) => {
        const sheet = document.querySelector<HTMLStyleElement>("#s")!.sheet!, one = document.querySelector("p")!;
        for (let i = 0; i < 20; i++) {
          if (way === "rule") { sheet.insertRule(`.k${i} { color: rgb(${i} 0 0) }`, i); one.className = `k${i}`; }
          else one.style.color = `rgb(${i} 0 0)`;
          await new Promise(requestAnimationFrame);
        }
        await new Promise(requestAnimationFrame);
      }, way))).each);
      await page.close();
    }
    ratio.push(cost[0]! / cost[1]!);
    console.log(`頁面有 ${rows * 2} 個元素：插入規則約 ${cost[0]!.toPrecision(1)} ms，改 style 屬性約 ${cost[1]!.toPrecision(1)} ms`);
  });
}
check("渲染時插入會多次重算，其他三種各 1 次", opened.now! > 5 && ["hook", "native", "static"].every((h) => opened[h] === 1));
check("動態值每一步多一條規則，style 屬性不會", ["now", "hook", "native"].every((h) => rules[h] === 60) && rules.static === 0);
check("插入規則的成本隨頁面變大，改 style 不會", ratio[2]! > 20 && ratio[2]! > ratio[0]! * 3, "");
finish();
