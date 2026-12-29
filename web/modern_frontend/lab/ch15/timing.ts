// effect 和繪製的先後（用 trace 錄），以及「先畫錯再修正」的那一格。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { trace } from "../tools/trace.ts";

const TIMES = 10;
let click = 0, others = 0, late = 0, early = 0;
const left: number[] = [];
const built = await buildApp({ root: "ch15/page" });
try {
  await stage({ built, open: null }, async ({ page, url }) => {
    for (const busy of [0, 30]) {
      await page.goto(`${url}/order?busy=${busy}`);
      let n = 0;
      for (const name of ["點擊", "計時器", "Transition"]) {
        let together = 0, before = 0;
        for (let i = 0; i < TIMES; i++) {
          n++;
          const spans = await trace(page, async () => {
            await page.getByRole("button", { name, exact: true }).click();
            await page.waitForTimeout(150);
          });
          const at = (label: string) => {
            const t = spans.find((e) => e.name === `${label} ${n}`)?.ts;
            if (t === undefined) throw new Error(`沒有錄到「${label}」`);
            return t;
          };
          const layout = at("layout effect"), effect = at("effect"), paint = spans.find((e) => e.name === "Paint" && e.ts > layout)?.ts;
          if (paint === undefined) throw new Error("提交之後沒有錄到繪製");
          if (effect < layout) throw new Error("effect 比 layout effect 早，和文件不符");
          if (effect < at("微任務")) together++;
          if (effect < paint) before++;
        }
        console.log(`${name}，渲染 ${busy} ms：和提交一口氣做完 ${together}/${TIMES}，比繪製早 ${before}/${TIMES}`);
        if (name === "點擊") click += together; else others += together;
      }
    }
    for (const [name, path] of [["useEffect", "/tip"], ["useLayoutEffect", "/tip?layout"]] as const) {
      await page.goto(url + path);
      let wrong = 0;
      for (let i = 0; i < TIMES; i++) {
        // 每個畫面繪製之前，記下提示框當時的位置。
        const lefts = await page.evaluate(() => new Promise<string[]>((done) => {
          const out: string[] = [];
          document.querySelector("button")!.click();
          const look = () => {
            const tip = document.getElementById("tip");
            if (tip) out.push(tip.style.left);
            if (out.length < 8) requestAnimationFrame(look); else done(out);
          };
          requestAnimationFrame(look);
        }));
        if (lefts[0] === "0px") wrong++;
        if (lefts.at(-1) === "0px") throw new Error("提示框一直沒有移到定位");
        await page.getByRole("button").click();
        await page.locator("#tip").waitFor({ state: "detached" });
      }
      if (name === "useEffect") late = wrong; else early = wrong;
      console.log(`${name}：${TIMES} 次裡有 ${wrong} 次先畫在錯的位置`);
    }
    await page.goto(`${url}/scroll`);
    for (const name of ["直接捲", "先 flushSync", "用 layout effect"]) {
      await page.reload();
      await page.getByRole("button", { name }).click();
      await page.waitForTimeout(50);
      left.push(await page.locator(".list").evaluate((e) => e.scrollHeight - e.clientHeight - e.scrollTop));
      console.log(`${name}：離底部還有 ${left.at(-1)} px`);
    }
  });
} finally { built.cleanup(); }
check("點擊引發的 effect 一律和提交一口氣做完", click === TIMES * 2);
check("計時器與 Transition 的 effect 另外排隊", others === 0);
check("layout effect 沒有畫錯過，effect 會", early === 0 && late > 0);
check("設完 state 馬上讀 DOM，差一筆", left[0]! > 0 && left[1] === 0 && left[2] === 0);
finish();
