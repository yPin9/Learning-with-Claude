// 換日期時，瀏覽器裡的 state 還在嗎？沒有 JavaScript 時還能用嗎？
import { buildRsc } from "../tools/rsc.ts";
import { withBrowser } from "../tools/stage.ts";

const app = await buildRsc("app", ["ch32/rsc"]);
const site = await app.serve();
await withBrowser(async (browser) => {
  const page = await browser.newPage(), errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(site.url);
  await page.waitForFunction(() => document.documentElement.dataset.hydrated === "yes");
  await page.waitForTimeout(100);
  await page.fill("#query", "tai");
  await page.click("#fold");
  const look = () => page.evaluate(() => ({ 日期: document.querySelector("#date")!.textContent, 搜尋: document.querySelector<HTMLInputElement>("#query")!.value, 清單: document.querySelector("#rooms")!.textContent, 報表: document.querySelector("#report")?.textContent?.split("\n")[1]?.replace("\t", " ") ?? "收著" }));
  const show = (when: string, r: Awaited<ReturnType<typeof look>>) => console.log(`${when}｜${Object.values(r).join("｜")}`);
  console.log("｜日期｜搜尋框｜清單｜報表");
  const before = await look();
  show("換日期前", before);
  const seen: string[] = [];
  page.on("request", (r) => seen.push(`${r.method()} ${new URL(r.url()).pathname}`));
  await page.click("#next");
  await page.waitForFunction((d) => document.querySelector("#date")!.textContent !== d, before.日期);
  const after = await look();
  show("換日期後", after);
  console.log(`換日期送出的請求：${seen.join("、")}`);
  if (after.搜尋 !== "tai" || after.報表 === "收著" || errors.length) throw new Error(`state 沒有留住：${errors.join()}`);

  const plain = await (await browser.newContext({ javaScriptEnabled: false })).newPage();
  await plain.goto(site.url);
  await plain.click("#next");
  console.log(`關掉 JavaScript，按後一天：${await plain.textContent("#date")}，清單 ${await plain.locator("#rooms li").count()} 列`);
});
await site.close();
app.cleanup();
