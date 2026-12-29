// context 的傳播規則、外部 store 的兩個陷阱。全部數次數。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

const tally = (log: string[]) => [...Map.groupBy(log, (x) => x)].map(([k, v]) => `${k} ${v.length}`).join("、") || "沒有任何元件執行";
const built = await buildApp({ root: "ch18" }), dev = await buildApp({ root: "ch18", mode: "development" });
const reach: string[] = [], tear: string[] = [], gaps: number[] = [], loop: Record<string, string> = {};
try {
  await stage({ built }, async ({ page }) => {
    console.log("-- 誰跟著跑");
    for (const name of ["主題字串換掉", "物件裡的主題換掉，名字沒變", "Provider 重跑，值都沒變"]) {
      await page.evaluate(() => { globalThis.log = []; });
      await page.getByRole("button", { name }).click();
      await page.waitForTimeout(80);
      reach.push(tally(await page.evaluate(() => globalThis.log)));
      console.log(`${name}：${reach.at(-1)}`);
    }
  });
  console.log("-- 渲染到一半，store 從版本 1 變成版本 2");
  for (const [how, label] of [["hand", "手寫 useState＋useEffect"], ["hook", "useSyncExternalStore"]] as const) {
    await stage({ built, open: `/tear?how=${how}` }, async ({ page }) => {
      await page.evaluate(() => { // 相鄰兩個畫面最久隔多久，代表主執行緒被佔住多久
        const w = globalThis as { gap?: number };
        let last = performance.now();
        w.gap = 0;
        const tick = () => { const now = performance.now(); w.gap = Math.max(w.gap!, now - last); last = now; requestAnimationFrame(tick); };
        requestAnimationFrame(tick);
      });
      await page.getByRole("button", { name: "打開" }).click();
      await page.locator("#cells i").first().waitFor();
      await page.waitForTimeout(500);
      const log = await page.evaluate(() => globalThis.log), gap = await page.evaluate(() => (globalThis as { gap?: number }).gap ?? 0);
      const end = await page.evaluate(() => [...Map.groupBy([...document.querySelectorAll("#cells i")], (el) => el.textContent)].map(([v, els]) => `版本 ${v} 有 ${els.length} 格`).join("、"));
      tear.push(end); gaps.push(gap);
      console.log(`${label}\n  ${log.find((x) => x.startsWith("第一次"))}；半秒後：${end}\n  格子共執行 ${log.filter((x) => x === "格").length} 次，畫面最久停住${gap > 150 ? "超過 150 ms" : gap < 100 ? "不到 100 ms" : `約 ${Math.round(gap)} ms`}`);
    });
  }
  console.log("-- selector 回傳新物件");
  for (const [b, mode] of [[dev, "開發版"], [built, "正式版"]] as const) for (const [how, label] of [["bad", "自寫 store，回傳新物件"], ["zustand", "Zustand，回傳新物件"], ["shallow", "Zustand＋useShallow"], ["good", "分開挑，渲染時才算"]] as const) {
    await stage({ built: b, open: `/loop?how=${how}` }, async ({ page, errors }) => {
      await page.waitForTimeout(200);
      const times = await page.evaluate(() => globalThis.log.length), text = await page.locator("#root").innerText();
      const said = [...new Set(errors.map((e) => e.split("\n")[0]!.slice(0, 110)))];
      loop[`${mode}${how}`] = `${text ? "有畫面" : "整頁空白"}`;
      console.log(`${mode}，${label}：執行 ${times} 次，${text ? "有畫面" : "整頁空白"}${said.map((e) => `\n  ${e}`).join("")}`);
    });
  }
} finally { built.cleanup(); dev.cleanup(); }
check("memo 擋不住 context，值沒變就不傳", reach[0] === "讀主題的 1" && reach[1] === "只用名字的 1" && reach[2] === "沒有任何元件執行");
check("手寫訂閱停在兩個版本，hook 只有一個版本", tear[0]!.includes("、") && tear[1] === "版本 2 有 40 格");
check("代價：發現不一致後一口氣重做，畫面停住", gaps[1]! > 150 && gaps[0]! < 100);
check("回傳新物件會讓頁面消失，另外兩種不會", ["bad", "zustand"].every((h) => loop[`正式版${h}`] === "整頁空白") && ["shallow", "good"].every((h) => loop[`正式版${h}`] === "有畫面"));
finish();
