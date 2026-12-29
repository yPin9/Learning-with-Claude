// hooks 的行為：迷你版與真的 React 各跑一次，相同的列一次，不同的兩個都列。
import { check, finish } from "../tools/check.ts";
import { buildApp } from "../tools/build.ts";
import { stage, type Stage } from "../tools/stage.ts";
import { both } from "../ch13/both.ts";

const click = (page: Stage["page"], name: string) => page.getByRole("button", { name, exact: true }).click();
const takeLog = (page: Stage["page"]) => page.evaluate(() => { const l = globalThis.log; globalThis.log = []; return l; });

const [m, r] = await both("ch14", ["/", "/counter", "/effects"], async ({ page, server }, path) => {
  const out: Record<string, string> = {};
  if (path === "/") {
    await page.locator('[data-id="5"]').waitFor();
    await click(page, "後一天");
    await page.locator('[data-id="1"]').waitFor();
    await page.locator("#query").click();
    await page.keyboard.type("tokyo");
    await page.waitForTimeout(100);
    out.排程板 = `${await page.locator("#date").innerText()}，框裡「${await page.locator("#query").inputValue()}」，格子 ${(await page.locator(".block").allInnerTexts()).join("、")}`;
    out.請求 = `${server.calls.length} 次`;
  } else if (path === "/counter") {
    out.第一次 = (await takeLog(page)).join("、");
    for (const name of ["值 ×3", "歸零", "函式 ×3"]) {
      await click(page, name);
      await page.waitForTimeout(30);
      out[name] = `畫面 ${await page.locator("output").innerText()}；${(await takeLog(page)).join("、")}`;
    }
  } else {
    await page.waitForTimeout(50);
    out.第一次 = (await takeLog(page)).join("、");
    for (const name of ["重畫", "換一天", "關掉"]) {
      await click(page, name);
      await page.waitForTimeout(50);
      out[name] = (await takeLog(page)).join("、");
    }
  }
  return out;
});
let same = 0;
for (const [i, title] of ["排程板", "計數器", "effect"].entries()) {
  console.log(`-- ${title}`);
  for (const [name, mine] of Object.entries(m[i]!)) {
    const theirs = r[i]![name]!;
    if (mine === theirs) { same++; console.log(`${name}：${mine}`); } else console.log(`${name}\n  迷你版      ${mine}\n  真的 React  ${theirs}`);
  }
}
check("排程板與 effect 順序完全相同", JSON.stringify([m[0], m[2]]) === JSON.stringify([r[0], r[2]]), `${same} 項相同`);

console.log("-- hook 放在 if 裡");
const answers: string[] = [];
for (const [name, overlays] of [["迷你版", []], ["真的 React", ["ch14/real"]]] as const) {
  const built = await buildApp({ root: "ch14", overlays: [...overlays], react: { jsxImportSource: "/mini" }, mode: "development" }); // 開發版才有完整的錯誤訊息
  await stage({ built, open: "/conditional" }, async ({ page, errors }) => {
    const text = () => page.locator("#root").evaluate((e) => e.querySelector("output")?.textContent ?? "（整頁空白）");
    await page.locator("output").waitFor();
    console.log(`${name}，替別人訂時：${await text()}`);
    await click(page, "改成自己訂");
    await page.waitForTimeout(50);
    answers.push(await text());
    console.log(`${name}，改成自己訂：${await text()}${errors.length ? `\n  ${errors.at(-1)!.split("\n")[0]}` : "，沒有任何錯誤"}`);
  });
  built.cleanup();
}
check("迷你版安靜地錯，React 大聲地錯", answers[0]!.includes("會議室 Kevin") && answers[1] === "（整頁空白）");
finish();
