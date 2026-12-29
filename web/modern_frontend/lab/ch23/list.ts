// 清單的進場、離場、換位置，以及動畫到一半反悔。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { serve } from "../ch02/serve.ts";

const running = () => document.getAnimations().map((a) => {
  const e = a.effect as KeyframeEffect, name = (a as CSSAnimation).animationName ?? (a as CSSTransition).transitionProperty ?? "element.animate";
  return `${e.pseudoElement ? e.pseudoElement.replace(/\(.*/, "") : `<${e.target?.tagName.toLowerCase()}>`} ${name.replace(/_t_\w+_/, "…")}`;
}).filter((x) => !x.endsWith("element.animate") || x.startsWith("<"));
const built = await buildApp({ root: "ch23" });
const got: Record<string, string> = {};
let moved = "";
try {
  for (const reducedMotion of ["no-preference", "reduce"] as const) for (const how of ["css", "flip", "view"]) {
    await stage({ built, open: `/?how=${how}`, context: { reducedMotion } }, async ({ page }) => {
      const out: string[] = [];
      await page.waitForTimeout(600); // 等第一次出現的過渡結束
      for (const name of ["新增", "取消客戶簡報", "依時間排"]) {
        await page.getByRole("button", { name }).click();
        await page.waitForTimeout(60);
        const n = await page.evaluate(running);
        out.push(`${name} ${n.length ? "有" : "沒有"}`);
        if (how === "css" && name === "依時間排" && n.length) moved = await page.evaluate(() => document.getAnimations().map((a) => ((a.effect as KeyframeEffect).target as HTMLElement).textContent).join("、"));
        await page.waitForTimeout(600);
      }
      got[how + reducedMotion] = out.join("、");
      console.log(`${reducedMotion === "reduce" ? "減少動態，" : ""}${{ css: "只有 @starting-style", flip: "再加 useFlip", view: "再加 <ViewTransition>" }[how]}：${out.join("、")}`);
    });
  }
  console.log(`只有 @starting-style，依時間排時重新淡入的是：${moved}`);
  await stage({ built, open: "/?how=flip" }, async ({ page }) => {
    await page.waitForTimeout(600);
    const r = await page.evaluate(async () => {
      const el = document.querySelector<HTMLElement>("#i6")!, y = () => Math.round(el.getBoundingClientRect().top), old = y();
      document.querySelector("button")!.click(); // 依時間排：供應商來訪從第一個變成最後一個
      await Promise.resolve();
      const first = { layout: el.offsetTop - document.querySelector("ul")!.offsetTop, seen: y() - old };
      await new Promise((r) => setTimeout(r, 600));
      return { first, end: y() - old };
    });
    got.flip = `${r.first.layout}/${r.first.seen}/${r.end}`;
    console.log(`FLIP：提交後，版面已經在第 ${r.first.layout / 40 + 1} 列，看起來只移動了 ${r.first.seen} px；結束時移動了 ${r.end} px`);
  });
} finally { built.cleanup(); }

const html = `<!doctype html><title>t</title><style>
  div { width: 50px; height: 20px; }
  #a { transition: transform 1s linear; } #a.open { transform: translateX(200px); }
  #b.open { animation: in 1s linear both; } #b.shut { animation: out 1s linear both; }
  @keyframes in { from { transform: translateX(0) } to { transform: translateX(200px) } }
  @keyframes out { from { transform: translateX(200px) } to { transform: translateX(0) } }
</style><div id="a"></div><div id="b"></div>`;
await serve({ "index.html": html }, async (browser, url) => {
  const page = await browser.newPage();
  await page.goto(url);
  const jump = await page.evaluate(async () => {
    const all = [...document.querySelectorAll<HTMLElement>("div")], x = () => all.map((el) => el.getBoundingClientRect().left);
    await new Promise(requestAnimationFrame);
    for (const el of all) el.className = "open";
    await new Promise((r) => setTimeout(r, 300)); // 才走到三成，使用者反悔
    const before = x();
    for (const el of all) el.className = "shut";
    const after = x();
    return after.map((v, i) => Math.round(Math.abs(v - before[i]!)));
  });
  got.jump = jump.map((n) => (n > 100 ? "跳" : n <= 5 ? "接" : String(n))).join("");
  console.log(`打開到一半就關閉：transition ${jump[0]! <= 5 ? "從目前位置往回走" : `跳了 ${jump[0]} px`}，keyframes ${jump[1]! > 100 ? "先跳到終點再往回走" : `跳了 ${jump[1]} px`}`);
});
check("@starting-style 管進場，不管離場；被 React 搬動的元素會重新進場一次", got["cssno-preference"] === "新增 有、取消客戶簡報 沒有、依時間排 有" && moved === "16:30 供應商來訪");
check("FLIP 管換位置，ViewTransition 三種都管", got["flipno-preference"]!.endsWith("取消客戶簡報 有、依時間排 有") && got["viewno-preference"] === "新增 有、取消客戶簡報 有、依時間排 有", got["flipno-preference"]);
check("減少動態時三種做法都沒有動畫", ["css", "flip", "view"].every((h) => !/ 有/.test(got[`${h}reduce`]!)));
check("FLIP：版面先到位，看起來還在原地", got.flip === "80/0/80", got.flip);
check("中途反悔：transition 接得上，keyframes 會跳", got.jump === "接跳");
finish();
