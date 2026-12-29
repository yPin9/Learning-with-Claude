// 同一份程式，不用與用 React Compiler 各讓幾個元件執行。60 間會議室。
// 加 --cases 會再用「現況＋編譯器」把 13 條壞毛病全部重跑，多花約 15 秒。
import { buildApp, kb, type Built } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { CASES } from "../tools/repro.ts";
import { stage } from "../tools/stage.ts";
import { typecheck } from "../tools/typecheck.ts";
import type {} from "../app/src/probe.ts"; // repro.ts 用到的 __probe 的型別
import { compiler, countRuns } from "./compiler.ts";

const BASE = ["ch15/app", "ch16/app", "ch17/app"], SPLIT = [...BASE, "ch18/app"], NOW = [...SPLIT, "ch21/app", "ch22/app"];
const VERSIONS: Record<string, string[]> = {
  "v1": [], "前三章": BASE, "前三章，改名": [...BASE, "ch39/named"], "ch18/app": SPLIT, "ch18/app 拿掉 memo": [...SPLIT, "ch39/plain"], "現況": NOW,
  "現況，Block 加 memo": [...NOW, "ch39/memo"], "現況，Block 不讀 context": [...NOW, "ch39/mine"],
};
const NAMES = ["Board", "Row", "Slot", "Block"];
type Counts = { type: string; pick: string; day: string; size: number };
const js = (b: Built) => b.assets.filter((a) => a.name.endsWith(".js")).reduce((n, a) => n + a.gzip, 0);

process.setMaxListeners(60); // 每次打包都登記一個清理函式
const got: Record<string, Counts> = {};
console.log("每欄是 Board／Row／Slot／Block 執行的次數");
for (const [name, overlays] of Object.entries(VERSIONS)) for (const on of name.endsWith("加 memo") ? [false] : [false, true]) {
  if (!on && overlays.at(-1)?.startsWith("ch39/")) { const t = typecheck(overlays); if (!t.ok) throw new Error(t.output); }
  const built = await buildApp({ overlays, plugins: [on ? compiler() : [], countRuns(NAMES)] });
  await stage({ built, server: { seed: "large" } }, async ({ page, errors }) => {
    await page.locator(".block").first().waitFor();
    const free = await page.evaluate(() => [1, 2].map((n) => { // 兩列各找一個沒被預約蓋住的空格
      const row = document.querySelector(`[data-room="r${n}"]`)!, taken = [...row.querySelectorAll(".block")].map((b) => b.getBoundingClientRect());
      const s = [...row.querySelectorAll<HTMLElement>(".slot")].find((e) => { const r = e.getBoundingClientRect(); return !taken.some((t) => r.left < t.right - 2 && r.right > t.left + 2); })!;
      return `[data-room="r${n}"] .slot[data-start="${s.dataset.start}"]`;
    }));
    const during = async (act: () => Promise<unknown>) => {
      await page.waitForTimeout(60);
      await page.evaluate(() => { globalThis.__ran = {}; });
      await act();
      await page.waitForTimeout(100);
      const ran = await page.evaluate(() => globalThis.__ran!);
      return NAMES.map((n) => ran[n] ?? 0).join("／");
    };
    await page.locator(free[0]!).click(); // 先選一格，之後量「換選」
    const type = await during(() => page.locator("#query").pressSequentially("r")); // 60 間都含 r，畫面不變
    const pick = await during(() => page.locator(free[1]!).click());
    if (!(await page.locator(free[1]!).getAttribute("class"))?.includes("on")) throw new Error("沒有真的選到");
    const day = await during(() => page.getByRole("button", { name: "後一天" }).click());
    if (errors.length) throw new Error(errors.join("\n"));
    got[name + (on ? "＋" : "")] = { type, pick, day, size: js(built) };
  });
  const c = got[name + (on ? "＋" : "")]!;
  console.log(`${on ? "　＋編譯器" : name}：打一個字 ${c.type}，換選一格 ${c.pick}，換一天 ${c.day}；gzip ${kb(c.size)}`);
  built.cleanup();
}
const slot = (k: string, what: "type" | "pick") => Number(got[k]![what].split("／")[2]), row = (k: string, what: "type" | "pick") => Number(got[k]![what].split("／")[1]);
check("v1：打字時的格子少一半，沒有歸零", slot("v1", "type") === 2880 && slot("v1＋", "type") === 1440);
check("前三章：編譯器一次也沒省到；改名之後換選時 60 列都不跑", got["前三章"]!.pick === got["前三章＋"]!.pick && row("前三章，改名＋", "pick") === 0);
check("拿掉 memo 只靠編譯器：列照跑，列裡面跳過", row("ch18/app 拿掉 memo＋", "pick") === 60 && slot("ch18/app 拿掉 memo＋", "pick") < 60);
check("現況：三個動作的次數完全相同", ["type", "pick", "day"].every((k) => got["現況"]![k as "type"] === got["現況＋"]![k as "type"]));
const day = (k: string) => got[k]!.day.split("／").at(-1);
check("換一天的 Block：加 memo 沒有用；不讀 context 再加編譯器，587 變 285", day("現況，Block 加 memo") === "587" && day("現況，Block 不讀 context") === "587" && day("現況，Block 不讀 context＋") === "285");
if (process.argv.includes("--cases")) {
  const built = await buildApp({ overlays: NOW, plugins: [compiler()] }), still: string[] = [];
  for (const [id, c] of Object.entries(CASES)) if ((await stage({ ...c.opts, built }, c.run)).bad) still.push(id);
  built.cleanup();
  console.log(`現況＋編譯器，13 條裡重現 ${still.length} 條：${still.join("、")}`);
  check("和沒有用編譯器時一樣剩 7 條", still.join() === "FE-01,FE-05,FE-06,FE-07,FE-10,FE-12,FE-13");
}
finish();
