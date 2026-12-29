// 狀態放錯地方的四種後果，全部在瀏覽器裡實際發生一次。
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage, type Stage } from "../tools/stage.ts";
import type {} from "../app/src/probe.ts"; // __probe 的型別

type Page = Stage["page"];
const click = (page: Page, name: string) => page.getByRole("button", { name }).first().click();

console.log("-- 衍生值：打一個字，每個畫面繪製前看一次");
const lag: number[] = [], boards: number[] = [];
for (const [name, overlays] of [["v1", []], ["ch16", ["ch16/app"]]] as const) {
  await stage({ overlays: [...overlays], init: "globalThis.__probe = {}", server: { seed: "large" } }, async ({ page }) => {
    await page.locator(".block").first().waitFor();
    await page.waitForTimeout(200);
    const seen = await page.evaluate(() => new Promise<string[]>((done) => {
      const out: string[] = [], input = document.querySelector<HTMLInputElement>("#query")!;
      globalThis.__probe!.Board = 0;
      input.addEventListener("input", () => {
        const look = () => {
          out.push(`框裡「${input.value}」，列出 ${document.querySelectorAll("#board [data-room]").length} 間`);
          if (out.length < 12) requestAnimationFrame(look); else done(out);
        };
        requestAnimationFrame(look);
      }, { once: true });
      input.focus();
      setTimeout(() => document.execCommand("insertText", false, "9"));
    }));
    const board = await page.evaluate(() => globalThis.__probe!.Board ?? 0);
    lag.push(seen.filter((x) => x === seen[0]).length === seen.length ? 0 : seen.filter((x) => x !== seen.at(-1)).length);
    boards.push(board);
    console.log(`${name}：Board 執行 ${board} 次；${[...new Set(seen)].join(" → ")}`);
  });
}

const built = await buildApp({ root: "ch16" });
const kept: string[] = [], edits: string[] = [];
try {
  await stage({ built, open: null }, async ({ page, url, browser }) => {
    console.log("-- 選取：存物件或存 id");
    await page.goto(`${url}/picked`);
    await click(page, "專案週報");
    const read = async () => { const r = `存物件「${await page.locator("#copy").innerText()}」，存 id「${await page.locator("#id").innerText()}」`; kept.push(r); return r; };
    console.log(`選取後：${await read()}`);
    const headers = { "x-user": "zhiming" };
    await page.request.patch(`${url}/api/bookings/5`, { headers, data: { start: "17:00", end: "18:00" } });
    await page.locator("#reload").click();
    await page.getByRole("button", { name: "17:00" }).waitFor();
    console.log(`志明改到 17:00：${await read()}`);
    await page.request.delete(`${url}/api/bookings/5`, { headers });
    await page.locator("#reload").click();
    await page.getByRole("button", { name: "17:00" }).waitFor({ state: "detached" });
    console.log(`志明取消了：${await read()}`);

    console.log("-- 編輯表單：從客戶簡報換到週會");
    for (const [how, label] of [["initial", "只給初始值"], ["effect", "用 effect 同步"], ["render", "渲染時比對"], ["key", "換 key"]] as const) {
      await page.goto(`${url}/edit?how=${how}`);
      await click(page, "週會");
      await page.waitForTimeout(80);
      const text = await page.locator("output").innerText();
      edits.push(text);
      console.log(`${label}：${text}；Fields 執行 ${await page.evaluate(() => globalThis.renders)} 次`);
    }

    console.log("-- 同一句備註放在五個地方");
    const spots = { dom: "只在 DOM", own: "那一列的 state", up: "父元件的 state", url: "網址", disk: "localStorage" };
    await page.goto(`${url}/lifetime`);
    for (const id of Object.keys(spots)) await page.locator(`#${id}`).fill("帶投影片");
    const alive = async (p: Page) => Promise.all(Object.keys(spots).map(async (id) => ((await p.locator(`#${id}`).inputValue()) ? "在" : "—")));
    await click(page, "重畫");
    const table = [["重新渲染", await alive(page)]] as [string, string[]][];
    await click(page, "收合"); await click(page, "收合");
    table.push(["離開畫面再回來", await alive(page)]);
    await page.reload();
    table.push(["重新整理", await alive(page)]);
    const other = await (await browser.newContext()).newPage();
    await other.goto(page.url());
    table.push(["把網址傳給同事", await alive(other)]);
    console.log(`事件｜${Object.values(spots).join("｜")}`);
    for (const [event, cells] of table) console.log(`${event}｜${cells.join("｜")}`);
    kept.push(table.map(([, c]) => c.join("")).join("/"));
  });
  const say: string[] = [];
  await stage({}, async ({ page }) => { // v1 的表單
    await page.locator('[data-room="seoul"] [data-start="16:00"]').click();
    await page.locator("#title").fill("面談");
    await page.locator("#submit").click();
    await page.locator("#message", { hasText: "訂好了" }).waitFor();
    await page.locator('[data-room="seoul"] [data-start="17:00"]').click();
    say.push(await page.locator("#message").innerText());
  });
  const report: string[] = [];
  let wrote = "";
  await stage({}, async ({ page }) => { // v1 的報表與選取，換日期之後
    const next = () => page.getByRole("button", { name: "後一天" }).click();
    const lines = async () => (await page.locator("#report-text").innerText()).split("\n").slice(1).map((l) => l.replace("\t", " ")).join("、");
    await page.locator('.block[data-id="5"]').waitFor();
    await page.locator('[data-room="seoul"] [data-start="16:00"]').click();
    await page.locator("#title").fill("面談");
    await page.locator("#report").click();
    report.push(await lines());
    await next();
    await page.locator('.block[data-id="1"]').waitFor();
    report.push(await lines());
    await page.locator("#report").click();
    report.push(await lines());
    const [request] = await Promise.all([page.waitForRequest((r) => r.method() === "POST"), page.locator("#submit").click()]);
    const body = request.postDataJSON() as { date: string; start: string };
    wrote = `${body.date} ${body.start}`;
  });
  console.log(`-- v1 換日期之後\n報表：12/2「${report[0]}」→ 換到 12/3「${report[1]}」→ 再按一次「${report[2]}」\n12/2 選了 16:00，換到 12/3 才送出，訂到 ${wrote}`);
  await stage({ built, open: "/form" }, async ({ page }) => {
    await click(page, "Seoul 16:00");
    await page.locator("#title").fill("面談");
    await page.locator("#submit").click();
    await page.locator("#message", { hasText: "訂好了" }).waitFor();
    await click(page, "Seoul 17:00");
    say.push(await page.locator("#message").innerText());
  });
  console.log(`-- 訂好 16:00 之後改選 17:00，還沒送出\nv1 的訊息「${say[0]}」；reducer 版的訊息「${say[1]}」`);
  check("算得出來的值不存，Board 從 2 次變 1 次", boards[0] === 2 && boards[1] === 1);
  check("存物件會停在舊的時間", kept[1]!.includes("存物件「專案週報 15:00") && kept[1]!.includes("存 id「專案週報 17:00"));
  check("只有換 key 與渲染時比對，兩個欄位都對", edits.map((t) => t.endsWith("週會／替 （自己）")).join() === "false,false,true,true");
  check("放得越外面，活得越久", kept[3] === "在在在在在/——在在在/———在在/———在—", kept[3]);
  check("v1 還說訂好了，reducer 版不會", say[0] === "訂好了" && say[1] === "");
  check("報表存的是按下那一刻的字，換日期不會跟著變", report[0] === report[1] && report[1] !== report[2]);
} finally { built.cleanup(); }
finish();
