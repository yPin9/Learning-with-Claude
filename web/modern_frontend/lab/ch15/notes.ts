// key 改成資料的 id 之後，備註跟著誰走。v1 與疊上 ch15/app 各跑一次。
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

const seen: string[][] = [];
for (const [name, overlays] of [["v1，key=索引", []], ["ch15，key=b.id", ["ch15/app"]]] as const) {
  await stage({ overlays: [...overlays] }, async ({ page }) => {
    const row = page.locator("#mine li").first(), go = (day: string) => page.getByRole("button", { name: day }).click();
    const read = async () => `${(await row.locator("span").innerText()).slice(12)}［${await row.locator("input").inputValue()}］`;
    await go("後一天");
    await page.locator('#mine [data-id="1"]').waitFor();
    await row.locator("input").fill("帶投影片");
    const steps = [await read()];
    await go("後一天");
    await page.locator('#mine [data-id="3"]').waitFor();
    steps.push(await read());
    await go("前一天");
    await page.locator('#mine [data-id="1"]').waitFor();
    steps.push(await read());
    console.log(`${name}\n  12/3 ${steps[0]} → 12/4 ${steps[1]} → 回到 12/3 ${steps[2]}`);
    seen.push(steps);
  });
}
check("v1 的備註會跑到別天的會議", seen[0]![1]!.includes("帶投影片"));
check("修正後不會，但換天再回來備註也不見了", seen[1]!.slice(1).every((s) => s.endsWith("［］")));
finish();
