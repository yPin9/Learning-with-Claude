// 疊上 ch21/app 的排程板，走一遍使用者會遇到的事。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage, type Stage } from "../tools/stage.ts";

type Page = Stage["page"];
const pick = (page: Page, room: string, start: string) => page.locator(`[data-room="${room}"] [data-start="${start}"]`).click();
const submit = async (page: Page) => { await page.locator("#submit").click(); await page.waitForTimeout(150); };
/** 使用者現在看到、也聽得到的：焦點在哪一欄、那一欄連到哪句說明、主旨還在不在。 */
const now = (page: Page) => page.evaluate(() => {
  const at = document.activeElement as HTMLInputElement, id = at.getAttribute("aria-describedby");
  return `焦點在 #${at.id}，${at.getAttribute("aria-invalid") ? "標示有錯" : "沒有標示"}，說明「${(id && document.getElementById(id)?.textContent) || ""}」；主旨「${document.querySelector<HTMLInputElement>("#title")!.value}」`;
});
const built = await buildApp({ overlays: ["ch21/app"] });
const seen: Record<string, string> = {};
try {
  await stage({ built }, async ({ page, errors }) => {
    const say = () => page.locator("#message").innerText();
    await page.locator('.block[data-id="5"]').waitFor();
    await pick(page, "tokyo", "14:30"); // 14:30–15:30，和 15:00 的專案週報重疊
    await page.locator("#title").fill("面談");
    await submit(page);
    console.log(`時段衝突：${(seen.conflict = await now(page))}`);
    await page.locator("#start").fill("19:30");
    console.log(`改了開始時間：結束變成 ${await page.locator("#end").inputValue()}，錯誤 ${await page.locator(".error").count()} 個`);
    await submit(page);
    console.log(`19:30 送出：${(seen.late = await now(page))}`);
    await pick(page, "seoul", "16:00");
    await page.locator("#title").fill("   ");
    await submit(page);
    console.log(`主旨只有空白：${(seen.blank = await now(page))}`);
    await page.locator("#title").fill("面談");
    await page.getByRole("button", { name: "後一天" }).click();
    console.log(`12/2 選好時段，換到隔天：「${(seen.moved = await page.locator("#moved").innerText())}」`);
    await submit(page);
    console.log(`送出後：「${(seen.done = await say())}」`);
    await pick(page, "seoul", "17:00");
    console.log(`再選 17:00：「${(seen.next = await say())}」`);
    if (errors.length) throw new Error(errors.join("\n"));
  });
} finally { built.cleanup(); }
check("衝突指到開始時間，內容還在", seen.conflict!.includes("#start，標示有錯") && seen.conflict!.includes("主旨「面談」"));
check("超過 20:00 指到結束時間", seen.late!.includes("#end，標示有錯"));
check("只有空白的主旨由後端擋下，指到主旨", seen.blank!.includes("#title，標示有錯"));
check("換日期會說明，訂好的訊息寫出日期", seen.moved!.includes("12月3日") && seen.done!.includes("12月3日"));
check("選別的時段後，不再說訂好了", seen.next === "");
finish();
