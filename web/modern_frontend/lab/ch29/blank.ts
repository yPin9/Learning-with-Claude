// 最後一道防線：#root 一直是空的，就顯示寫在 HTML 裡的說明。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { APP, breakable } from "./versions.ts";

const built = await buildApp({ overlays: [...APP, "ch29/blank"], plugins: [breakable(["Board"])] });
const seen: Record<string, boolean[]> = {};
try {
  let mode = "";
  await stage({ built, open: null, server: { handler: (req, res) => {
    if (mode !== "腳本 404" || !req.url?.endsWith(".js")) return false;
    res.writeHead(404).end(); return true;
  } } }, async ({ browser, url }) => {
    const looks = await Promise.all(["正常", "渲染時出錯，沒有邊界"].map((m) => look(m)));
    mode = "腳本 404";
    looks.push(await look(mode));
    for (const l of looks) console.log(l);
    async function look(name: string) {
      const page = await browser.newPage();
      if (name.startsWith("渲染")) await page.addInitScript('globalThis.__break = "Board"');
      await page.goto(url, { waitUntil: "load" });
      const down = page.locator("#down"), at = [];
      for (const ms of [1000, 5000]) { await page.waitForTimeout(ms); at.push(await down.isVisible()); }
      await page.close();
      seen[name] = at;
      return `${name}：1 秒後${at[0] ? "有" : "沒有"}說明，6 秒後${at[1] ? "有" : "沒有"}說明`;
    }
  });
} finally { built.cleanup(); }
check("只有空白的頁面會出現說明，而且不會一打開就閃", seen["正常"]!.join() === "false,false" && seen["渲染時出錯，沒有邊界"]!.join() === "false,true" && seen["腳本 404"]!.join() === "false,true");
finish();
