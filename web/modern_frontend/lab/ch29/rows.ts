// 兩個補充：邊界細到一列；讀取失敗不是例外，邊界不會有動靜。
import type { Plugin } from "vite";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { APP } from "./versions.ts";

/** 把 Board.tsx 裡的 <Row … /> 包進邊界，等於練習 1 要改的那幾行。 */
const perRow: Plugin = {
  name: "per-row", enforce: "pre",
  transform(code, id) {
    if (!id.endsWith("/app/src/Board.tsx")) return;
    const row = /<Row\b[^>]*\/>/;
    if (!row.test(code)) throw new Error("Board.tsx 的寫法變了，包不進去");
    return `import { ErrorBoundary } from "./ErrorBoundary.tsx";\n${code.replace(row, (jsx) => `
      <ErrorBoundary key={r.id} name={r.name} resetKeys={[bookings]} fallback={() => (
        <div className="row" role="row" aria-rowindex={i + 2}>
          <span className="room" role="rowheader">{r.name}</span>
          <span role="gridcell" className="failed" style={{ gridColumn: "2 / -1" }}>{r.name} 的時段讀不出來，請先不要訂這一間</span>
        </div>
      )}>${jsx}</ErrorBoundary>`)}`;
  },
};
const built = await buildApp({ overlays: APP, plugins: [perRow] });
try {
  await stage({ built, server: { seed: "dirty" } }, async ({ page }) => {
    await page.getByRole("button", { name: "後一天" }).click();
    await page.locator(".failed").waitFor();
    const rows = await page.locator("#board [data-room]").evaluateAll((els) => els.map((e) => (e as HTMLElement).dataset.room)); // [data-room] 都是 HTMLElement
    console.log(`一列一個邊界：還能用 ${rows.join("、")}；另一列寫「${await page.locator(".failed").innerText()}」`);
    check("壞掉的只有 Seoul 那一列", rows.join() === "taipei,tokyo" && (await page.locator(".failed").count()) === 1);
  });
  await stage({ built, server: { handler: (req, res) => {
    if (!req.url?.includes("date=2026-12-03")) return false;
    res.writeHead(500, { "content-type": "application/json" }).end('{"code":"E-5000"}'); return true;
  } } }, async ({ page, errors }) => {
    await page.locator('.block[data-id="5"]').waitFor();
    await page.getByRole("button", { name: "後一天" }).click();
    await page.waitForTimeout(300);
    const title = await page.locator("#date").innerText(), rows = await page.locator(".block").allInnerTexts();
    console.log(`後端回 500：出錯的區塊 ${await page.locator(".failed").count()} 塊，標題「${title}」，格子「${rows.join("、")}」，主控台 ${errors.length} 個錯誤`);
    check("讀取失敗時，邊界沒有動靜", (await page.locator(".failed").count()) === 0 && errors.length === 1, errors.join());
  });
} finally { built.cleanup(); }
finish();
