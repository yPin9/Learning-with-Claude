// 把整個排程板 v1 跑在你寫的 React 上，再數打一個字會重算幾個格子。用法：node practice-c/board.ts <你的目錄>
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { check, finish } from "../tools/check.ts";
import { buildApp, kb, LAB } from "../tools/build.ts";
import { stage } from "../tools/stage.ts";
import type {} from "../app/src/probe.ts"; // 借 __probe 的型別

const mine = process.argv[2];
if (!mine) { console.error("用法：node practice-c/board.ts <目錄>"); process.exit(2); }
const ANSWERS = path.join(LAB, "answers/fixed/src");
const SPLIT = ["Board.tsx", "BoardContext.tsx", "Row.tsx", "Slot.tsx", "useBookings.ts", "useVisibleRooms.ts"]; // FE-04 的修法：拆 context、列加 memo

// 匯入 react 與 react-dom/client 的地方，全部改指到你的檔案。
const alias = [{ find: /^react(-dom\/client)?$/, replacement: "/mini/react.ts" }];

async function run(name: string, mini: boolean, split: boolean): Promise<{ steps: string; slots: number }> {
  const extra = fs.mkdtempSync(path.join(os.tmpdir(), "practice-c-"));
  try {
    if (mini) fs.cpSync(path.resolve(mine!), path.join(extra, "mini"), { recursive: true }); // 上面已確認有給
    fs.mkdirSync(path.join(extra, "src"));
    if (split) for (const f of SPLIT) fs.copyFileSync(path.join(ANSWERS, f), path.join(extra, "src", f));
    const built = await buildApp({ overlays: [path.relative(LAB, extra)], ...(mini ? { react: { jsxImportSource: "/mini" }, config: { resolve: { alias } } } : {}) });
    try {
      const steps = await stage({ built }, async ({ page, errors }) => {
        const button = (n: string) => page.getByRole("button", { name: n, exact: true });
        await page.locator('.block[data-id="5"]').waitFor();
        await button("後一天").click();
        await page.locator('.block[data-id="1"]').waitFor();
        await page.locator('[data-room="seoul"] [data-start="16:00"]').click();
        await page.locator("#title").fill("面談");
        await button("送出").click();
        await page.locator('[data-room="seoul"] .block').waitFor();
        await button("使用率報表").click();
        const seen = [await page.locator("#date").innerText(), await page.locator("#message").innerText(), (await page.locator(".block").allInnerTexts()).join("、"), (await page.locator("#report-text").innerText()).split("\n").at(-1)];
        if (errors.length) throw new Error(errors.join("\n"));
        return seen.join("｜");
      });
      const slots = await stage({ built, init: "globalThis.__probe = {}", server: { seed: "large" } }, async ({ page }) => {
        await page.locator(".block").first().waitFor();
        await page.waitForTimeout(100);
        if (!(await page.evaluate(() => globalThis.__probe!.Slot))) throw new Error("一開始就沒有數到格子，量測無效");
        await page.evaluate(() => { globalThis.__probe!.Slot = 0; });
        await page.locator("#query").pressSequentially("r"); // 60 間都含 r，畫面不會變
        await page.waitForTimeout(400);
        return page.evaluate(() => globalThis.__probe!.Slot!);
      });
      console.log(`${name}：${kb(built.assets.filter((a) => a.name.endsWith(".js")).reduce((n, a) => n + a.gzip, 0))}，打一個 r，格子重算 ${slots} 次`);
      return { steps, slots };
    } finally { built.cleanup(); }
  } finally { fs.rmSync(extra, { recursive: true, force: true }); }
}

const v1 = await run("迷你版＋排程板 v1", true, false);
const split = await run("迷你版＋拆開 context、列加 memo", true, true);
const real = await run("真的 React＋排程板 v1", false, false);
const realSplit = await run("真的 React＋拆開 context、列加 memo", false, true);
console.log(`操作一輪：${v1.steps}`);
check("換日期、選時段、送出、報表，四種組合結果相同", new Set([v1, split, real, realSplit].map((r) => r.steps)).size === 1);
check("迷你版上，memo 與 context 真的省下重算", v1.slots > 1000 && split.slots === 0);
finish();
