// 收到的不全是自己的錯。擴充功能的錯用假堆疊模擬（真的擴充功能裝不進這個實驗）。
import { stampHtml } from "../ch34/plugins.ts";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { events, triage, until } from "./receive.ts";

const cases: [string, string][] = [
  ["自己的程式", "run('openRoom')"],
  ["瀏覽器擴充功能", 'reportError(Object.assign(new Error("翻譯失敗"), { stack: "Error: 翻譯失敗\\n    at t (chrome-extension://abcdefgh/content.js:1:20)" }))'],
  ["別的網域的腳本，沒開 CORS", 'dispatchEvent(new ErrorEvent("error", { message: "Script error." }))'],
  ["自己的程式丟出字串", 'setTimeout(() => { throw "壞了"; })'],
];
const built = await buildApp({ root: "ch42/page", overlays: ["ch42/app"], plugins: [stampHtml("1.0")] });
const got: string[] = [];
try {
  await stage({ built, open: null }, async ({ page, server, url }) => {
    console.log("實際的來源｜正在線上的是 1.0｜已經部署 1.1");
    for (const [name, code] of cases) {
      server.reports.length = 0;
      await page.goto(url); await page.waitForFunction("globalThis.run");
      await page.evaluate(code);
      await until(() => server.reports.length > 0);
      const e = events(server.reports)[0]!;
      got.push(triage(e, "1.0"));
      console.log(`${name}｜${triage(e, "1.0")}｜${triage(e, "1.1")}`);
    }
  });
} finally { built.cleanup(); }
check("自己的錯沒有被當成雜訊", got[0] === "自己的" && got[3] === "看不出來源" && got[1] === "別人的程式" && got[2] === "看不出來源");
finish();
