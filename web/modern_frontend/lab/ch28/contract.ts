import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

const runs: Record<string, { sent: number; n: Record<string, number>; text: string; errors: string[] }> = {};
for (const mode of ["production", "development"] as const) {
  const built = await buildApp({ root: "ch28", mode });
  try {
    for (const [how, name] of [["cached", "use＋快取的 Promise"], ["mine", "自己寫的 read()"], ["render", "在渲染裡新建 Promise"]] as const) {
      if (mode === "development" && how !== "render") continue;
      await stage({ built, open: `/contract?how=${how}`, server: { latency: 50 } }, async ({ page, server, errors }) => {
        await page.waitForTimeout(700);
        const r = { sent: server.calls.length, n: await page.evaluate(() => globalThis.__n), text: (await page.locator("#root").innerText()).replace(/\n/g, "、"), errors };
        runs[mode + how] = r;
        if (mode === "production") console.log(`${name}：0.7 秒內${r.sent > 10 ? "超過 10" : ` ${r.sent}`} 個請求，畫面「${r.text}」` + (how === "render" ? "" : `，Rows 開始 ${r.n["Rows 開始"]} 次、走完 ${r.n["Rows 走完"]} 次，初始值函式 ${r.n["初始值函式"]} 次`));
        else console.log(`開發版的主控台：${errors[0]?.split("\n")[0] ?? "沒有訊息"}`);
      });
    }
  } finally { built.cleanup(); }
}
check("沒到就從頭再來：開始的次數比走完多", runs.productioncached!.n["Rows 開始"]! > 1 && runs.productioncached!.n["Rows 走完"] === 1 && runs.productioncached!.text.includes("專案週報"));
check("自己寫的 read() 也能啟動 Suspense", runs.productionmine!.text.includes("專案週報") && runs.productionmine!.sent === 1);
check("在渲染裡新建 Promise：請求停不下來，畫面永遠是讀取中", runs.productionrender!.sent > 10 && runs.productionrender!.text === "讀取中");
finish();
