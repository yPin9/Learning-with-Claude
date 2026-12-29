// React 幫你擋住哪些、沒擋哪些。沒有任何 CSP。
import { start } from "../server/api.ts";
import { buildApp } from "../tools/build.ts";
import { withBrowser } from "../tools/stage.ts";
import { tryOne, UPLOAD, uploaded } from "./attack.ts";
import type { Way } from "./src/ways.tsx";

const TITLE = '</script><script>globalThis.ran = [1]</script>'; // 有人把這串當成會議主旨
const embed = (safe: boolean) => {
  const json = JSON.stringify({ title: TITLE });
  return `<!doctype html><meta charset="utf-8"><script>window.DATA = ${safe ? json.replaceAll("<", "\\u003c") : json}</script>`;
};
const built = await buildApp({ root: "ch41" });
const server = await start({ publicDir: built.dir, handler(req, res) {
  if (req.url === UPLOAD) { res.writeHead(200, { "content-type": "text/javascript" }).end(uploaded); return true; }
  if (req.url?.startsWith("/embed")) { res.writeHead(200, { "content-type": "text/html" }).end(embed(req.url.endsWith("safe"))); return true; }
  return false;
} });
const NAMES: [Way, string][] = [
  ["text", "<p>{值}</p>"], ["attribute", "<p title={值}>"], ["link", "<a href={值}>"],
  ["html", "dangerouslySetInnerHTML"], ["ref", "ref.current.innerHTML = 值"], ["goto", "location.href = 值"], ["frame", "<iframe srcDoc={值}>"], ["script", "script.src = 值"],
];
try {
  await withBrowser(async (browser) => {
    const page = await browser.newPage();
    console.log("寫法｜外來的字串被執行了嗎");
    let bad = 0;
    for (const [way, name] of NAMES) { const ran = await tryOne(page, server.url, way); if (ran) bad++; console.log(`${name}｜${ran ? "執行了" : "沒有"}`); }
    for (const [path, name] of [["/embed", "伺服器輸出 <script>JSON.stringify(值)</script>"], ["/embed?safe", "同上，把 < 換成 \\u003c"]] as const) {
      await page.goto(server.url + path);
      const ran = await page.evaluate(() => globalThis.ran !== undefined);
      if (ran) bad++;
      console.log(`${name}｜${ran ? "執行了" : "沒有"}`);
    }
    if (!bad) throw new Error("一個都沒有執行，攻擊字串大概寫壞了，量測無效");
    await page.goto(server.url);
    await page.evaluate(() => globalThis.show("link", "javascript:alert(1)"));
    console.log(`React 把 javascript: 連結改成：${(await page.locator("#link").getAttribute("href"))!}`);
  });
} finally { await server.close(); built.cleanup(); }
