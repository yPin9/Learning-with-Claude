// 對話框、受控與否、複合元件、無外觀 hook：用開發版＋StrictMode 走一遍。
import type { Page } from "@playwright/test";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

const built = await buildApp({ root: "ch20", mode: "development" });
/** 把 onClose 前面的判斷拿掉，變成最直覺的寫法，看會怎樣。 */
const unguard = { name: "unguard", enforce: "pre" as const, transform(code: string, id: string) {
  if (!id.endsWith("/Dialog.tsx")) return null;
  const bad = code.replace("(e) => { if (!e.currentTarget.open) onClose(); }", "onClose");
  if (bad === code) throw new Error("沒有找到要拿掉的判斷");
  return bad;
} };
const seen: Record<string, string> = {};
const go = <T>(query: string, fn: (page: Page, log: () => Promise<string[]>) => Promise<T>) =>
  stage({ built, open: `/?${query}` }, async ({ page, errors }) => {
    const r = await fn(page, () => page.evaluate(() => globalThis.log));
    if (errors.length) throw new Error(errors.join("\n"));
    return r;
  });
const pressed = (page: Page, root = "#root") => page.locator(`${root} [aria-pressed="true"]`).allInnerTexts();
try {
  console.log("-- 對話框");
  for (const dismiss of ["anywhere", "esc", "buttons"] as const) {
    const r = await go(`show=dialog&dismiss=${dismiss}`, async (page, log) => {
      const opener = page.getByRole("button", { name: "取消週會" }), box = page.getByRole("dialog", { name: "取消週會？" });
      const out: string[] = [];
      for (const [how, act] of [["點外面", () => page.mouse.click(5, 5)], ["Esc", () => page.keyboard.press("Escape")], ["✕", () => page.getByRole("button", { name: "關閉" }).click()]] as const) {
        if (!(await box.isVisible())) { await opener.click(); await box.waitFor(); await page.waitForTimeout(50); }
        await act();
        await page.waitForTimeout(50);
        const gone = !(await box.isVisible()), back = await opener.evaluate((el) => el === document.activeElement);
        out.push(`${how}${gone ? `關閉${back ? "" : "（焦點沒回來）"}` : "沒反應"}`);
      }
      return `${out.join("、")}；onClose ${(await log()).length} 次`;
    });
    seen[dismiss] = r;
    console.log(`${dismiss}：${r}`);
  }
  for (const mode of ["development", "production"] as const) await stage({ root: "ch20", mode, plugins: [unguard], open: "/?show=dialog" }, async ({ page }) => {
    await page.getByRole("button", { name: "取消週會" }).click();
    await page.waitForTimeout(200);
    seen[mode] = `${await page.locator("dialog").count() ? "開著" : "一打開就不見"}，onClose ${(await page.evaluate(() => globalThis.log)).length} 次`;
    console.log(`onClose 不檢查，${mode === "development" ? "開發版" : "正式版"}：${seen[mode]}`);
  });

  console.log("-- 會議長度，外面規定最長 60 分");
  for (const [how, label] of [["hook", "useControllable"], ["copy", "抄進 state"]] as const) {
    seen[how] = await go(`show=length&how=${how}`, async (page) => {
      await page.getByRole("button", { name: "90 分" }).click();
      const refused = await pressed(page);
      await page.getByRole("button", { name: "設成 60" }).click();
      return `按 90 被拒絕後顯示 ${refused}，外面設成 60 後顯示 ${await pressed(page)}`;
    });
    console.log(`${label}：${seen[how]}`);
  }
  seen.none = await go("show=length&start=none", async (page) => {
    const out = [`一開始 ${await pressed(page)}`];
    await page.getByRole("button", { name: "90 分" }).click();
    out.push(`按 90 顯示 ${await pressed(page)}`);
    await page.getByRole("button", { name: "設成 60" }).click();
    out.push(`外面設成 60 顯示 ${await pressed(page)}`);
    await page.getByRole("button", { name: "清除" }).click();
    out.push(`外面設回 undefined 顯示 ${await pressed(page)}`);
    return out.join("，");
  });
  console.log(`value 從 undefined 開始：${seen.none}`);

  console.log("-- 第二個選項外面多包一層 <div>");
  await go("show=choices", async (page) => {
    for (const name of ["複製", "context"]) {
      const group = page.getByRole("group", { name });
      await group.getByLabel("60 分").click();
      seen[name] = (await group.locator("input:checked").evaluateAll((els) => els.map((e) => (e as HTMLInputElement).value))).join("、");
      console.log(`${name}：點 60 分之後，選到的是 ${seen[name]}`);
    }
  });

  console.log("-- 同一個 useRange，兩種外觀");
  seen.range = await go("show=range", async (page) => {
    await page.locator("#board").getByRole("button", { name: "15:00" }).click();
    await page.locator("#board").getByRole("button", { name: "14:00" }).click();
    await page.locator("#list").getByRole("button", { name: "14:30" }).click();
    const on = (root: string) => page.locator(`${root} [aria-pressed="true"]`).evaluateAll((els) => els.map((e) => e.getAttribute("aria-label") ?? e.textContent).join("、"));
    return `格子：先點 15:00 再點 14:00，選到 ${await on("#board")}；清單：點 14:30，選到 ${await on("#list")}`;
  });
  console.log(seen.range);
  seen.group = await go("show=group", async (page) => {
    await page.getByRole("button", { name: "跳到第一欄" }).click();
    return `焦點在 #${await page.evaluate(() => document.activeElement?.id)}，輸入框的祖先有 ${await page.locator("#title").evaluate((el) => { let n = 0; for (let p = el.parentElement; p && p.id !== "root"; p = p.parentElement) n++; return n; })} 層`;
  });
  console.log(`Fragment ref：${seen.group}`);
} finally { built.cleanup(); }
check("三種 dismiss 各自允許的離開方式都對，焦點都回到按鈕", !Object.values(seen).some((s) => s.includes("焦點沒回來")) && seen.anywhere!.endsWith("3 次") && seen.esc!.endsWith("2 次") && seen.buttons!.endsWith("1 次"));
check("拿掉判斷，只有開發版會壞", seen.development!.startsWith("一打開就不見") && seen.production!.startsWith("開著"));
check("受控時聽外面的；抄進 state 就不聽", seen.hook!.includes("顯示 30 分") && seen.hook!.endsWith("顯示 60 分") && seen.copy!.includes("顯示 90 分"));
check("undefined 不能當成「沒有選」", seen.none!.endsWith("undefined 顯示 90 分"));
check("隔一層之後，複製會斷、context 不會", seen["複製"] === "30" && seen.context === "60");
check("往回點也選得到整段，兩邊互不影響", seen.range!.includes("14:00、14:30、15:00") && seen.range!.endsWith("選到 14:30"));
check("Fragment ref 找得到裡面的輸入框，沒有多出外層", seen.group === "焦點在 #title，輸入框的祖先有 1 層");
finish();
