// 同一塊畫面，瀏覽器交給輔助科技的內容。grid 版很長，只印 Tokyo 那一列附近。
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { BEFORE, GRID } from "./versions.ts";

const read = (overlays: string[]) => stage({ overlays }, async ({ page }) => {
  await page.locator(".block").first().waitFor();
  return (await page.locator("#board").ariaSnapshot()).split("\n");
});
const before = await read(BEFORE), after = await read(GRID);
console.log("-- 可以點的 div");
for (const line of before) console.log(line);
console.log(`-- grid（共 ${after.length} 行，摘 Tokyo 14:30 到 16:00）`);
console.log(after[0]);
for (const line of after.filter((l) => /rowheader "Tokyo|gridcell "Tokyo (14:30|15:00|16:00)/.test(l))) console.log(line);
check("div 版沒有任何一格出現在樹上", !before.some((l) => l.includes("16:00")));
check("grid 版說得出 15:00 到 16:00 有人訂了", after.some((l) => l.includes('gridcell "Tokyo 15:00 到 16:00，專案週報"')));
finish();
