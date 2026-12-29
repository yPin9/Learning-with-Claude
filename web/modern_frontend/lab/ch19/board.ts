// 排程板的樣式改成 layer＋light-dark()＋容器查詢之後，實際驗收。
import AxeBuilderSource from "axe-core";
import type { Page } from "@playwright/test";
import { buildApp, kb } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

const loaded = (page: Page) => page.locator('[data-id="5"]').waitFor();
const scroll = (page: Page) => page.locator("#board").evaluate((el) => el.scrollWidth - el.clientWidth);
/** 對比不足的文字。axe 沒檢查到任何文字就丟例外，免得把「沒量到」當成「沒問題」。 */
async function contrast(page: Page): Promise<string[]> {
  await page.evaluate(AxeBuilderSource.source);
  const r = await page.evaluate(async () => {
    const axe = (globalThis as unknown as { axe: { run: (c: Document, o: object) => Promise<{ passes: { nodes: unknown[] }[]; violations: { nodes: { target: string[]; any: { data: { contrastRatio: number } }[] }[] }[] }> } }).axe;
    const out = await axe.run(document, { runOnly: ["color-contrast"] });
    return { passed: out.passes.flatMap((p) => p.nodes).length, bad: out.violations.flatMap((v) => v.nodes).map((n) => `${n.target.join(" ")} ${n.any[0]!.data.contrastRatio}:1`) };
  });
  if (r.passed + r.bad.length === 0) throw new Error("axe 沒有檢查到任何文字");
  return r.bad;
}
const theme = (page: Page, name: string) => page.evaluate((t) => { document.documentElement.dataset.theme = t; }, name);

const v1 = await buildApp(), next = await buildApp({ overlays: ["ch21/app", "ch19/app"] });
const wide: string[] = [];
let bad: string[] = [], light: string[] = [];
try {
  for (const [label, built] of [["v1", v1], ["ch19/app", next]] as const) {
    const css = built.assets.filter((a) => a.name.endsWith(".css")).reduce((n, a) => n + a.gzip, 0);
    await stage({ built, context: { viewport: { width: 1000, height: 800 } }, open: null }, async ({ page, url }) => {
      await page.coverage.startCSSCoverage();
      await page.goto(url);
      await loaded(page);
      const files = await page.coverage.stopCSSCoverage();
      const total = files.reduce((n, f) => n + (f.text?.length ?? 0), 0), used = files.flatMap((f) => f.ranges).reduce((n, r) => n + r.end - r.start, 0);
      if (!total) throw new Error("沒有錄到 CSS");
      wide.push(`${await scroll(page)}`);
      console.log(`${label}：CSS gzip ${kb(css)}，一打開用到 ${Math.round((used / total) * 100)}%；視窗 1000 px 時板子要橫向捲動 ${wide.at(-1)} px`);
    });
  }
  await stage({ built: next }, async ({ page }) => {
    await loaded(page);
    await page.locator('[data-room="seoul"] [data-start="16:00"]').click();
    const weights = await page.locator(".row[data-room] .room").evaluateAll((els) => els.map((el) => `${el.firstChild!.textContent} ${getComputedStyle(el).fontWeight}`));
    console.log(`選 Seoul 16:00 之後，名稱的粗細：${weights.join("、")}`);
    await page.locator("#title").fill("   ");
    await page.locator("#submit").click(); // 讓表單的錯誤文字出現
    await page.locator("#title-error").waitFor();
    light = await contrast(page);
    const page1 = await page.locator("body").evaluate((el) => getComputedStyle(el).backgroundColor);
    await page.evaluate(() => { document.documentElement.style.colorScheme = "dark"; });
    const page2 = await page.locator("body").evaluate((el) => getComputedStyle(el).backgroundColor);
    await page.evaluate(() => { document.documentElement.style.colorScheme = ""; });
    await theme(page, "dark");
    const page3 = await page.locator("body").evaluate((el) => getComputedStyle(el).backgroundColor);
    bad = await contrast(page);
    console.log(`對比不足：淺色 ${light.length} 處，深色 ${bad.length} 處${bad.map((b) => `\n  ${b}`).join("")}`);
    console.log(`背景：原本 ${page1}；用 JavaScript 設 color-scheme ${page2}；用 data-theme ${page3}`);
    check("只有選到的那一列變粗", weights.filter((w) => w.endsWith("700")).join() === "Seoul 700");
    check("data-theme 會換色；直接設 color-scheme 不會（打包後的 light-dark 被改寫了）", page1 === page2 && page1 !== page3);
  });
} finally { v1.cleanup(); next.cleanup(); }
check("窄的板子不必橫向捲動", Number(wide[0]) > 0 && wide[1] === "0");
check("淺色全部合格；深色抓到寫死的顏色", light.length === 0 && bad.length === 1, bad.join());
finish();
