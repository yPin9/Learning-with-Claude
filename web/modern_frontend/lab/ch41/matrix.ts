// 六個洞 × 五份政策：同樣的程式，同樣的外來字串，只換 CSP。
import { start } from "../server/api.ts";
import { buildApp } from "../tools/build.ts";
import { withBrowser } from "../tools/stage.ts";
import { tryOne, UPLOAD, uploaded } from "./attack.ts";
import { POLICIES } from "./policies.ts";
import type { Way } from "./src/ways.tsx";

const HOLES: [Way, string][] = [["html", "innerHTML（React）"], ["ref", "innerHTML（ref）"], ["goto", "location.href"], ["frame", "srcDoc 載入上傳檔"], ["script", "script.src 上傳檔"], ["evaluate", "new Function"]];
const built = await buildApp({ root: "ch41", config: { html: { cspNonce: "__NONCE__" } } });
try {
  const rows = HOLES.map(([, name]) => [name]);
  await withBrowser(async (browser) => {
    for (const [, csp] of POLICIES) {
      const server = await start({ publicDir: built.dir, ...(csp && { csp }), handler(req, res) {
        if (req.url !== UPLOAD) return false;
        res.writeHead(200, { "content-type": "text/javascript" }).end(uploaded);
        return true;
      } });
      const page = await browser.newPage();
      for (const [i, [way]] of HOLES.entries()) rows[i]!.push((await tryOne(page, server.url, way)) ? "執行了" : "擋下");
      await page.close();
      await server.close();
    }
  });
  console.log(["寫法", ...POLICIES.map(([n]) => n)].join("｜"));
  for (const r of rows) console.log(r.join("｜"));
  if (rows.some((r) => r[1] !== "執行了")) throw new Error("沒有 CSP 時應該全部執行，攻擊字串寫壞了");
} finally { built.cleanup(); }
