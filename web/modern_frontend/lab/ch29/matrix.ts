// 弄壞一塊，數剩下幾塊還能用。「能用」是真的操作一次，不是看得到就算。
import type { Locator, Page } from "@playwright/test";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { APP, BEFORE, breakable } from "./versions.ts";

const PARTS = ["ReportButton", "Header", "Board", "BookingForm", "MyList", "BoardProvider"];
const VERSIONS = { "沒有邊界": BEFORE, "整頁一個": [...BEFORE, "ch29/app", "ch29/one"], "ch29/app": APP, "再包報表": [...APP, "ch29/header"] };
const quick = { timeout: 1000 };
// [要操作的東西, 操作之後怎麼確認有效]
const WORKS: Record<string, [target: string, act: (p: Page, target: Locator) => Promise<unknown>]> = {
  選時段: ['[data-room="seoul"] [data-start="16:00"]', (_, t) => t.click(quick)],
  填表單: ["#title", (_, t) => t.fill("面談", quick)],
  按報表: ["#report", async (p, t) => { await t.click(quick); await p.locator("#report-text").waitFor(quick); }],
  看清單: ["#mine h2", (_, t) => t.waitFor(quick)],
  換日期: ["text=後一天", async (p, t) => { await t.click(quick); await p.locator('#date[data-date="2026-12-03"]').waitFor(quick); }],
};
async function works(p: Page): Promise<string[]> {
  const ok: string[] = [];
  for (const [name, [target, act]] of Object.entries(WORKS)) {
    const at = p.locator(target);
    if ((await at.count()) && (await act(p, at).then(() => true, () => false))) ok.push(name);
  }
  return ok;
}
const table: Record<string, Record<string, string[]>> = {};
for (const [name, overlays] of Object.entries(VERSIONS)) {
  table[name] = {};
  const built = await buildApp({ overlays, plugins: [breakable(PARTS)] });
  try {
    await stage({ built, open: null }, async ({ browser, url }) => {
      for (const part of ["沒有", ...PARTS]) {
        const page = await browser.newPage();
        await page.addInitScript(`globalThis.__break = ${JSON.stringify(part)}`);
        await page.goto(url);
        await page.waitForTimeout(150);
        table[name]![part] = await works(page);
        await page.close();
      }
    });
  } finally { built.cleanup(); }
}
const total = Object.keys(WORKS).length;
if (Object.values(table).some((t) => t["沒有"]!.length !== total)) throw new Error("沒弄壞時也有功能不能用，量測無效");
console.log(`弄壞的元件：${Object.keys(VERSIONS).join("／")}（${total} 件事裡還能做幾件）`);
for (const part of PARTS) console.log(`${part}：${Object.values(table).map((t) => t[part]!.length).join("／")}`);
console.log(`ch29/app 弄壞 ReportButton 之後，還能做：${table["ch29/app"]!["ReportButton"]!.join("、")}`);
const row = (v: string) => PARTS.map((p) => table[v]![p]!.length).join();
check("沒有邊界和整頁一個，壞一塊就全部不能用", row("沒有邊界") === "0,0,0,0,0,0" && row("整頁一個") === "0,0,0,0,0,0");
check("每塊一個，壞的只有那一塊", row("ch29/app") === "3,3,4,4,4,0", row("ch29/app"));
check("報表自己一個邊界，就不會帶走日期", row("再包報表").startsWith("4,"), row("再包報表"));
finish();
