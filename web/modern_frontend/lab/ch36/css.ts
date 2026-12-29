// 只改一行 CSS，板子蓋住了右邊的清單。jsdom 與真的瀏覽器各說什麼。
import { stripVTControlCharacters } from "node:util";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { runTests } from "./run-tests.ts";

const overlays = ["ch15/app", "ch36/changes/covered"];
const { cases } = await runTests("ch36/css", overlays);
for (const c of cases) console.log(`jsdom　　${c.name}：${c.ok ? "綠" : `紅，${c.why}`}`);

const results: string[] = [];
for (const [name, o] of [["原本的樣式", ["ch15/app"]], ["改過的樣式", overlays]] as const) {
  results.push(await stage({ overlays: [...o] }, async ({ page }) => {
    const item = page.getByRole("listitem").filter({ hasText: "供應商來訪" });
    await item.waitFor();
    const t = performance.now();
    try {
      await item.getByRole("button", { name: "取消" }).click({ timeout: 1500 });
      await item.waitFor({ state: "detached" });
      return `Chromium　${name}：綠（${(performance.now() - t).toFixed(0)} ms）`;
    } catch (e) { return `Chromium　${name}：紅，${stripVTControlCharacters((e as Error).message).split("\n").find((l) => l.includes("intercepts"))?.trim().replace(/^- /, "") ?? (e as Error).message}`; } // Playwright 丟的一定是 Error
  }));
  console.log(results.at(-1));
}
check("jsdom 沒發現，真的瀏覽器發現了", cases.every((c) => c.ok) && results[0]!.includes("綠") && /紅.*intercepts pointer events/.test(results[1]!));
finish();
process.exit();
