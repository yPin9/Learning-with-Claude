// 例外從哪裡丟出來，決定誰接得到。正式版 React。
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

const LABEL: Record<string, string> = {
  render: "渲染", effect: "effect", updater: "setState 的更新函式", handler: "事件處理函式", timer: "setTimeout", async: "async 函式，await 之後",
  hook: "useTransition 的 async 動作", loose: "單獨匯入的 startTransition", action: "useActionState 的動作", forward: "先 catch，再存進 state 丟出", self: "邊界自己的後備畫面", flaky: "只壞一次的渲染（Transition）",
};
const fell: Record<string, string> = {}, logs: Record<string, string[]> = {};
await stage({ root: "ch29", open: null }, async ({ page, url }) => {
  for (const [name, label] of Object.entries(LABEL)) {
    await page.goto(`${url}/?case=${name}`);
    await page.locator("#ok").waitFor();
    await page.getByRole("button", { name: "動手" }).click();
    await page.waitForTimeout(150);
    const text = (await page.locator("#root").innerText()).trim();
    fell[name] = !text ? "整頁空白" : text.includes("暫時無法顯示") ? "接住了" : "畫面照舊";
    logs[name] = await page.evaluate(() => log);
    console.log(`${label}｜${fell[name]}｜${[...new Set(logs[name].filter((l) => l !== "渲染一次"))].join("、")}`);
  }
  console.log(`渲染壞掉時，React 先後試了 ${logs.render!.filter((l) => l === "渲染一次").length} 次才放棄`);

  await page.goto(`${url}/?case=cached`);
  const retry = page.getByRole("button", { name: "再試一次" }), title = page.locator(".title");
  await retry.click(); await retry.click(); await page.waitForTimeout(100);
  const kept = await title.count();
  await page.locator("input").check(); await retry.click(); await title.waitFor();
  console.log(`失敗的 Promise 留著：按兩次再試，標題出現 ${kept} 次；先丟掉快取：出現「${await title.innerText()}」`);
  check("快取沒丟掉就救不回來", kept === 0);
});
const by = (what: string) => Object.keys(fell).filter((k) => fell[k] === what).join();
check("邊界接得到的六種", by("接住了") === "render,effect,updater,hook,action,forward", by("接住了"));
check("接不到、畫面也沒反應", by("畫面照舊") === "handler,timer,async,loose,flaky", by("畫面照舊"));
check("後備畫面自己壞掉，整頁空白", by("整頁空白") === "self", by("整頁空白"));
check("被接住的錯誤不會觸發 window error", !logs.render!.some((l) => l.startsWith("window")));
finish();
