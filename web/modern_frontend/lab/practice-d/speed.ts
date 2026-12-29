// 60 間要不要最佳化？量按一次 ↓ 佔用主執行緒多久。用正式版 React，CPU 放慢四倍。
import fs from "node:fs";
import path from "node:path";
import { start } from "../server/api.ts";
import { withBrowser } from "../tools/stage.ts";
import { check, finish } from "../tools/check.ts";
import { buildPicker } from "./build.ts";

const HERE = import.meta.dirname, answer = fs.readFileSync(path.join(HERE, "solution/Picker.tsx"), "utf8");
const inner = answer.replace("  return (\n    <div className=\"picker\">", "  const Item = (p: React.ComponentProps<\"li\">) => <li {...p} />;\n  return (\n    <div className=\"picker\">").replace("<li key", "<Item key").replace("</li>", "</Item>");
if (!inner.includes("<Item key")) throw new Error("解答改過了，換不出對照版");

/** 送 30 次 ↓，每次都算到版面做完為止，回傳中位數（毫秒）與沿用的選項比例。 */
async function measure(code: string, sizes: number[]): Promise<{ ms: number; kept: boolean }[]> {
  const dir = fs.mkdtempSync(path.join(HERE, "my-speed-"));
  process.once("exit", () => fs.rmSync(dir, { recursive: true, force: true }));
  fs.writeFileSync(path.join(dir, "Picker.tsx"), code);
  const built = await buildPicker(path.join(dir, "Picker.tsx"), "production"), server = await start({ publicDir: built.dir });
  fs.rmSync(dir, { recursive: true, force: true });
  try {
    return await withBrowser(async (browser) => {
      const page = await browser.newPage(), cdp = await page.context().newCDPSession(page), out: { ms: number; kept: boolean }[] = [];
      await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
      for (const n of sizes) {
        await page.goto(`${server.url}/?case=many&n=${n}`);
        await page.getByRole("combobox").focus();
        await page.keyboard.press("ArrowDown");
        await page.getByRole("option").nth(n - 1).waitFor({ state: "attached" });
        out.push(await page.evaluate(async () => {
          const input = document.querySelector('[role="combobox"]')!, first = document.querySelector('[role="option"]'), times: number[] = []; // 上面已等到選項出現
          for (let i = 0; i < 30; i++) {
            const t = performance.now(), before = input.getAttribute("aria-activedescendant");
            input.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true, cancelable: true }));
            await Promise.resolve(); // React 在微任務裡完成這次渲染
            void document.body.offsetHeight;
            times.push(performance.now() - t);
            if (input.getAttribute("aria-activedescendant") === before) throw new Error("按了 ↓ 沒有移動，量測無效");
          }
          return { ms: times.sort((a, b) => a - b)[15] ?? NaN, kept: first === document.querySelector('[role="option"]') };
        }));
      }
      return out;
    });
  } finally { await server.close(); built.cleanup(); }
}
const SIZES = [60, 1000];
const good = await measure(answer, SIZES), bad = await measure(inner, SIZES);
for (const [name, rows] of [["參考解答", good], ["選項元件定義在元件裡面", bad]] as const) for (const [i, r] of rows.entries()) console.log(`${name}，${SIZES[i]} 間：${r.ms.toFixed(1)} ms，選項${r.kept ? "沿用" : "全部重建"}`);
check("60 間離長任務（50 ms）還很遠", good[0]!.ms < 25); // 兩種大小都量過才會走到這裡
check("定義在裡面會全部重建", good.every((r) => r.kept) && bad.every((r) => !r.kept));
finish();
