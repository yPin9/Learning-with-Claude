// 同一個動作，整頁重畫與局部更新各增減幾個元素。
import path from "node:path";
import { withBrowser } from "../tools/stage.ts";
import { serve } from "./serve.ts";

const ACTIONS = ["搜尋框打一個 t", "選 Tokyo 09:30", "換到後一天"] as const;
await withBrowser(async (browser) => {
  for (const [dir, name] of [["naive", "整頁重畫"], ["solution", "局部更新"]] as const) {
    const server = await serve(path.join(import.meta.dirname, dir));
    try {
      const got: string[] = [];
      for (const action of ACTIONS) {
        const page = await browser.newPage();
        await page.goto(server.page);
        await page.locator('.block[data-id="5"]').waitFor();
        const total = await page.locator("#app *").count();
        await page.evaluate(() => {
          const g = globalThis as { __n?: number }; g.__n = 0;
          const size = (n: Node) => (n instanceof Element ? 1 + n.querySelectorAll("*").length : 0);
          new MutationObserver((l) => { for (const m of l) for (const n of [...m.addedNodes, ...m.removedNodes]) g.__n! += size(n); }).observe(document.body, { childList: true, subtree: true });
        });
        if (action === ACTIONS[0]) { await page.locator("#query").click(); await page.keyboard.type("t"); await page.locator('[data-room="seoul"]').waitFor({ state: "detached" }); }
        if (action === ACTIONS[1]) { await page.locator('[data-room="tokyo"] [data-start="09:30"]').click(); await page.locator(".slot.on").waitFor(); }
        if (action === ACTIONS[2]) { await page.locator("#next").click(); await page.locator('.block[data-id="1"]').waitFor(); }
        const n = await page.evaluate(() => (globalThis as { __n?: number }).__n!);
        got.push(`${action} ${n}`);
        if (action === ACTIONS[0]) got.unshift(`畫面共 ${total} 個元素`);
        await page.close();
      }
      console.log(`${name}：${got.join("｜")}`);
    } finally { await server.close(); }
  }
});
