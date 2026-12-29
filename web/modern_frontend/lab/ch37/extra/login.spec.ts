// 排程板沒有登入，這裡用攔截器加一個最小的：/login 發 cookie，/me 看 cookie 說你是誰。
import { expect, test } from "../fixtures.ts";

let logins = 0;
test.use({
  backend: {
    handler: (req, res) => {
      if (req.url === "/login") { logins++; res.setHeader("set-cookie", "sid=yijun; HttpOnly; Path=/"); res.end("ok"); return true; }
      if (req.url === "/me") { res.setHeader("content-type", "text/plain; charset=utf-8"); res.end(/sid=(\w+)/.exec(req.headers.cookie ?? "")?.[1] ?? "沒有登入"); return true; }
      return false;
    },
  },
});
test("登入一次，存成狀態，給全新的 context 用", async ({ browser, server }) => {
  const first = await browser.newContext(), page = await first.newPage();
  await page.goto(`${server.url}/login`);
  const state = await first.storageState(); // 給 { path } 就會寫成檔案
  for (const [storageState, who] of [[undefined, "沒有登入"], [state, "yijun"]] as const) {
    const context = await browser.newContext(storageState ? { storageState } : {}), p = await context.newPage();
    await p.goto(`${server.url}/me`);
    await expect(p.locator("body")).toHaveText(who);
    await context.close();
  }
  expect(logins).toBe(1);
  await first.close();
});
