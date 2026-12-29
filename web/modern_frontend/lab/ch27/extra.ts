// 兩個小實驗：巢狀資料的瀑布；日期存在 state 或直接訂閱網址，對 Transition 的差別。
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

const LATENCY = 200, at: { path: string; t: number }[] = [];
await stage({ root: "ch27/extra", open: null, server: { latency: (_, path) => { at.push({ path, t: performance.now() }); return LATENCY; } } }, async ({ page, url, errors }) => {
  const waves: number[] = [];
  for (const [name, path] of [["元件各自抓", "/component"], ["路由的 loader", "/loader"]] as const) {
    at.length = 0;
    await page.goto(url + path);
    await page.locator("#done").waitFor();
    if (at.length !== 3) throw new Error(`預期 3 個請求，實際 ${at.length} 個`);
    // 和前一個請求相差超過半個延遲，就算新的一波。
    const n = 1 + at.filter((r, i) => i > 0 && r.t - at[i - 1]!.t > LATENCY / 2).length;
    waves.push(n);
    console.log(`${name}：${at.length} 個請求分 ${n} 波（${at.map((r) => `${r.path.replace("/api/", "")} 第 ${Math.round((r.t - at[0]!.t) / LATENCY)} 波後`).join("、")}）`);
  }
  check("元件各自抓是三波，loader 是一波", waves.join() === "3,1");

  const kept: boolean[] = [];
  for (const [name, path] of [["訂閱網址（useSyncExternalStore）", "/store"], ["存在 state（useState）", "/state"]] as const) {
    await page.goto(url + path);
    await page.locator("#titles", { hasText: "專案週報" }).waitFor();
    await page.getByRole("button", { name: "後一天" }).click();
    await page.waitForTimeout(LATENCY / 2);
    const old = await page.locator("#titles").isVisible(), wait = await page.locator("#wait").count();
    kept.push(old && wait === 0);
    console.log(`${name}：讀取途中，畫面上是${wait ? "「讀取中…」" : `「${await page.locator("#titles").innerText()}」`}`);
    await page.locator("#titles", { hasText: "週會" }).waitFor();
  }
  check("只有存在 state 的版本，Transition 才留得住舊畫面", kept.join() === "false,true");
  check("主控台沒有錯誤", errors.length === 0, errors.join());
});
finish();
