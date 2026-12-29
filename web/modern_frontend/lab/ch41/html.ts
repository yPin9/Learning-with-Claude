// 真的需要放 HTML 時：強制 Trusted Types 之後，同一個元件收到字串、TrustedHTML 會怎樣；以及瀏覽器內建的清理。
import { start } from "../server/api.ts";
import { buildApp } from "../tools/build.ts";
import { withBrowser } from "../tools/stage.ts";
import { POLICIES } from "./policies.ts";

const built = await buildApp({ root: "ch41", config: { html: { cspNonce: "__NONCE__" } } }), server = await start({ publicDir: built.dir, csp: POLICIES.at(-1)![1]! });
try {
  await withBrowser(async (browser) => {
    const page = await browser.newPage();
    await page.goto(server.url);
    await page.waitForFunction(() => typeof globalThis.show === "function");
    const look = () => page.locator("#root").innerHTML().then((h) => h || "（整棵樹被移除）");
    await page.evaluate(() => globalThis.show("text", "公告"));
    console.log(`原本的畫面：${await look()}`);
    await page.evaluate(() => globalThis.show("html", "<b>停水公告</b>"));
    await page.waitForTimeout(100);
    console.log(`__html 給字串：${await look()}`);
    await page.reload();
    await page.waitForFunction(() => typeof globalThis.show === "function");
    await page.evaluate(() => {
      type Html = { createPolicy: (n: string, r: { createHTML: (s: string) => string }) => { createHTML: (s: string) => string } };
      const policy = (globalThis as unknown as { trustedTypes: Html }).trustedTypes.createPolicy("notice", { createHTML: (s) => s.replaceAll("<", "&lt;") }); // 示範用：全部跳脫
      globalThis.show("html", policy.createHTML("<b>停水公告</b>"));
    });
    await page.waitForTimeout(100);
    console.log(`__html 給 TrustedHTML：${await look()}`);
    console.log(`setHTML()：${await page.evaluate(() => {
      const box = document.createElement("div");
      (box as unknown as { setHTML: (s: string) => void }).setHTML('<b>停水公告</b><img src="x" onerror="globalThis.ran = [1]"><a href="javascript:1">詳情</a><script>1</script>'); // 型別還沒有這個方法
      return box.innerHTML;
    })}`);
  });
} finally { await server.close(); built.cleanup(); }
