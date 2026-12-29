// 虛擬清單少建立了四分之三的列，有沒有弄壞什麼？和現況逐鍵對照，再試頁內搜尋與列印。
import type { Plugin } from "vite";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { NOW, VERSIONS } from "./versions.ts";

/** 故意拿掉「停留點附近的列要留著」，確認下面的對照抓得到。 */
const forget: Plugin = {
  name: "forget-near", enforce: "pre",
  transform(code, id) {
    if (!id.endsWith("/useWindow.ts")) return;
    const line = "for (let i = near - SPARE; i <= near + SPARE; i++) wanted.add(i);";
    if (!code.includes(line)) throw new Error("useWindow.ts 的寫法變了，弄不壞它");
    return code.replace(line, "");
  },
};
const KEYS = ["ArrowDown", "ArrowUp", "ArrowRight", "ArrowLeft", "PageDown", "PageUp", "Home", "End", "Control+Home", "Control+End", "滾輪", "滾輪"];
const STEPS = 200;
type Walk = { path: string[]; keys: Set<string>; scrolled: number; rows: number; found: boolean; printed: number; blank: number };

async function walk(overlays: string[], plugins: Plugin[] = []): Promise<Walk> {
  const built = await buildApp({ overlays, plugins });
  try {
    return await stage({ built, server: { seed: "large" } }, async ({ page, errors }) => {
      await page.locator(".block").first().waitFor();
      const rows = await page.locator("#board [data-room]").count();
      const found = await page.evaluate(() => { const hit = (window as unknown as { find: (s: string) => boolean }).find("Room 40"); getSelection()?.removeAllRanges(); return hit; });
      await page.evaluate(() => scrollTo(0, 0));
      await page.locator('[data-room="r1"] [role="gridcell"]').first().focus();
      let seed = 20261202;
      const random = () => { seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
      const path: string[] = [], keys = new Set<string>();
      let scrolled = 0, blank = 0;
      await page.mouse.move(600, 500);
      for (let i = 0; i < STEPS; i++) {
        const key = KEYS[Math.floor(random() * KEYS.length)]!;
        keys.add(key);
        if (key === "滾輪") {
          const before = await page.evaluate(() => scrollY);
          await page.mouse.wheel(0, Math.round(random() * 4000 - 2000));
          await page.evaluate(() => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r))));
          if (await page.evaluate(() => scrollY) !== before) scrolled++;
          // 板子蓋住的地方，正中間應該要有一列；沒有就是露白
          if (await page.evaluate(() => { const b = document.querySelector("#board")!.getBoundingClientRect(); return b.top < 350 && b.bottom > 450 && !document.elementFromPoint(300, 400)?.closest("[data-room]"); })) blank++;
        } else await page.keyboard.press(key);
        path.push(await page.evaluate(() => document.activeElement?.getAttribute("aria-label") ?? "<body>"));
      }
      await page.evaluate(() => { addEventListener("beforeprint", () => { document.title = String(document.querySelectorAll("#board [data-room]").length); }); });
      await page.pdf();
      const printed = Number(await page.title());
      if (errors.length) throw new Error(errors.join("\n"));
      return { path, keys, scrolled, rows, found, printed, blank };
    });
  } finally { built.cleanup(); }
}
const now = await walk(NOW), windowed = await walk(VERSIONS["虛擬清單"]!), broken = await walk(VERSIONS["虛擬清單"]!, [forget]);
const differ = (w: Walk) => w.path.filter((x, i) => x !== now.path[i]).length;
console.log(`${STEPS} 個隨機動作，用到 ${now.keys.size} 種，滾輪真的捲動 ${now.scrolled} 次`);
for (const [name, w] of [["現況", now], ["虛擬清單", windowed], ["虛擬清單，不留停留點", broken]] as const) {
  console.log(`${name}：建立 ${w.rows} 列，焦點和現況不同 ${differ(w)} 次，掉到 <body> ${w.path.filter((p) => p === "<body>").length} 次，捲完露白 ${w.blank} 次；頁內搜尋 Room 40 ${w.found ? "找得到" : "找不到"}；列印時有 ${w.printed} 列`);
}
check("每種按鍵都用到，滾輪也真的捲動過", now.keys.size === new Set(KEYS).size && now.scrolled > 20);
check("虛擬清單的鍵盤行為和現況完全相同", windowed.rows < now.rows / 2 && differ(windowed) === 0 && windowed.blank === 0);
check("拿掉那一行，對照會抓到", differ(broken) > 20 && broken.path.includes("<body>"));
check("頁內搜尋只有現況找得到；列印兩邊都是 60 列", now.found && !windowed.found && now.printed === 60 && windowed.printed === 60);
finish();
