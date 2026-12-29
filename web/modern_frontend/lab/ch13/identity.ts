// 輸入框裡打過的字、焦點，跟著誰走？
import { check, finish } from "../tools/check.ts";
import { both, NAMES } from "./both.ts";

// 一、FE-03：在「週會」打備註，然後取消「週會」。
const paths = ["/notes?key=index", "/notes?key=id", "/notes?key=random"];
const [m1, r1] = await both("ch13", paths, async ({ page }, path) => {
  const rows = page.locator("#mine li");
  await rows.nth(0).locator("input").fill("帶投影片");
  if (path.endsWith("random")) await page.getByRole("button", { name: "重畫" }).click();
  else await rows.nth(0).locator(".cancel").click();
  await page.waitForTimeout(50);
  const all = await rows.evaluateAll((li) => li.map((x) => `${x.querySelector("span")!.textContent!.slice(12)}［${x.querySelector("input")!.value}］`));
  return all.join("、");
});
paths.forEach((p, i) => console.log(`${p.split("?")[1]!.padEnd(10)} ${i < 2 ? "取消週會" : "只是重畫"} → ${m1[i]}`));
check("迷你版和真的 React 相同", JSON.stringify(m1) === JSON.stringify(r1));

// 二、同一個位置，什麼情況會被當成「同一個」。
const [[m2], [r2]] = await both("ch13", ["/identity"], async ({ page }) => {
  for (const input of await page.locator("article input").all()) await input.fill("打過的字");
  await page.getByRole("button", { name: "切換" }).click();
  await page.waitForTimeout(50);
  return page.locator("article").evaluateAll((all) => all.map((a) => `${a.querySelector("input")!.value ? "留著" : "不見"}  ${a.dataset.scene}`));
});
console.log(m2!.join("\n"));
check("迷你版和真的 React 相同", m2!.length === 5 && JSON.stringify(m2) === JSON.stringify(r2));

// 三、游標正在某一列時反轉清單；再試排程板的搜尋框。
const [m3, r3] = await both("ch13", ["/notes?key=id", "/"], async ({ page }, path) => {
  if (path === "/") {
    await page.locator("#query").click();
    await page.keyboard.type("tokyo");
    await page.waitForTimeout(50);
    return `搜尋框打 tokyo，剩「${await page.locator("#query").inputValue()}」`;
  }
  const where: string[] = [];
  for (const title of ["週會", "客戶簡報"]) {
    await page.locator("#mine li", { hasText: title }).locator("input").focus();
    await page.getByRole("button", { name: "反轉" }).evaluate((b: HTMLElement) => b.click()); // 不用滑鼠點，免得焦點先跑掉
    await page.waitForTimeout(50);
    where.push(`${title}：${(await page.evaluate(() => document.activeElement?.closest("li")?.querySelector("span")?.textContent?.slice(12))) ?? "沒有焦點"}`);
  }
  return `反轉後的焦點 ${where.join("，")}`;
});
[m3, r3].forEach((lines, i) => lines.forEach((l) => console.log(`${NAMES[i]}  ${l}`)));
check("搜尋框不再失焦", m3[1]!.includes("「tokyo」") && m3[1] === r3[1]);
finish();
