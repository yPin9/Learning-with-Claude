// 300 列、每列 1 毫秒。開始重算約 60 毫秒後真的點一下另一顆按鈕，看輪到它時做到哪裡。
import { check, finish } from "../tools/check.ts";
import { both, NAMES } from "../ch13/both.ts";

const heavy = (modes: string[]) => modes.map((m) => `/heavy?mode=${m}`);
const [mini, real] = await both("ch14", heavy(["block", "slice"]), async ({ page }, path) => {
  await page.locator('[data-i="299"]').waitFor();
  await page.waitForTimeout(100);
  const at = async (id: string) => { const b = (await page.locator(id).boundingBox())!; return [b.x + b.width / 2, b.y + b.height / 2] as const; };
  const start = await at("#start"), tap = await at("#tap"), again = await at("#again");
  const done = () => page.waitForFunction(() => globalThis.lab.ms > 0 && globalThis.lab.tap !== "");
  void page.mouse.click(...start); // 不等它：點擊的處理函式可能會佔住主執行緒
  await page.waitForTimeout(60);
  await page.mouse.click(...tap);
  await done();
  const first = await page.evaluate(() => globalThis.lab);

  if (path.endsWith("click") || path.endsWith("timer")) return { first };

  void page.mouse.click(...start);
  await page.waitForTimeout(100);
  await page.mouse.click(...again); // 做到一半又來一個更新
  await page.waitForFunction(() => document.querySelector('[data-i="299"]')!.textContent === "第 4 版");
  const second = await page.evaluate(() => globalThis.lab);

  if (path.endsWith("block")) return { first, second };

  const during = await page.evaluate(async () => { // 每隔 100 毫秒更新一次，共 10 次
    globalThis.lab.commits = 0;
    const button = document.querySelector<HTMLElement>("#again")!;
    for (let i = 0; i < 10; i++) { button.click(); await new Promise((r) => setTimeout(r, 100)); }
    return globalThis.lab.commits;
  });
  return { first, second, during };
}, "", heavy(["click", "timer", "transition"]));
const line = (name: string, x: { tap: string; frames: number; ms: number }) => console.log(`${name}\n  點擊在${x.tap}\n  途中 ${x.frames} 個畫面，全部 ${x.ms.toFixed(0)} ms`);

line("迷你版，一口氣做完", mini[0]!.first);
line("迷你版，每 5 毫秒讓出", mini[1]!.first);
["點擊裡直接 setState", "計時器裡 setState", "包在 startTransition 裡"].forEach((n, i) => line(`${NAMES[1]}，${n}`, real[i]!.first));
const three = [["迷你版，一口氣做完", mini[0]!], ["迷你版，每 5 毫秒讓出", mini[1]!], ["真的 React，startTransition", real[2]!]] as const;
console.log("做到一半再更新一次：");
for (const [n, x] of three) console.log(`  ${n}：Row 執行 ${x.second!.rows} 次，提交 ${x.second!.commits} 次`);
console.log("每隔 100 毫秒更新一次，共 10 次，這段期間：");
for (const [n, x] of three.slice(1)) console.log(`  ${n}：提交 ${x.during} 次`);
const row = (s: string) => Number(s.match(/第 (\d+) 列/)?.[1]);
check("不讓出時，點擊要等全部做完", row(mini[0]!.first.tap) === 300 && row(real[0]!.first.tap) === 300);
check("一直被打斷就永遠畫不出來（迷你版的缺點）", mini[1]!.during === 0 && real[2]!.during! > 0);
check("讓出時，點擊中途就處理", row(mini[1]!.first.tap) < 200 && row(real[2]!.first.tap) < 200);
finish();
