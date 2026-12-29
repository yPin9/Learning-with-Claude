// 清洗：哪些個資拿得掉，哪一種拿不掉。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { events, until } from "./receive.ts";

const thrown: [string, string][] = [
  ["把不是 JSON 的內容拿去解析", 'JSON.parse("阿哲績效改善面談")'],
  ["訊息裡有信箱", 'throw new Error("寄信給 linda@example.com 失敗")'],
  ["訊息裡有網址", 'throw new Error("GET https://app.example/?q=阿哲 失敗")'],
  ["訊息裡有編號與日期", 'throw new Error("預約 10234 在 2026-12-08 衝突")'],
  ["使用者的資料放在引號裡", "throw new Error('找不到會議 \"阿哲績效改善面談\"')"],
  ["讀不到屬性（要留著）", "null.split"],
  ["React 的錯誤代碼（要留著）", 'throw new Error("Minified React error #418")'],
  ["直接把主旨接在後面", 'throw new Error("訂房失敗：阿哲績效改善面談")'],
];
const built = await buildApp({ root: "ch42/page", overlays: ["ch42/app"] });
try {
  await stage({ built, open: "/?q=阿哲&to=linda@example.com" }, async ({ page, server }) => {
    await page.waitForFunction("globalThis.run");
    for (const [, code] of thrown) await page.evaluate((c) => { setTimeout(() => { new Function(c)(); }); }, code);
    await until(() => server.reports.length > 0);
    const got = events(server.reports);
    console.log("情況｜送出的訊息");
    for (const [i, [name]] of thrown.entries()) console.log(`${name}｜${got[i]?.message}`);
    console.log(`頁面｜${got[0]?.path}`);
    const text = (n: number) => JSON.stringify(got.slice(0, n));
    check("前七種都沒有留下個資", got.length === 8 && !/阿哲|面談|linda|10234|12-08/.test(text(7)));
    check("除錯要用的留著", got[5]!.message.includes("'split'") && got[6]!.message.includes("#418"));
    check("第八種清不掉（已知限制）", got[7]!.message.includes("阿哲"));
  });
} finally { built.cleanup(); }
finish();
