// 兩種病、三種寫法：匯入順序對調時誰的顏色贏，兩個延後載入的面板會不會互相改色。
import fs from "node:fs";
import path from "node:path";
import { buildApp, type BuildOptions } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

/** 模擬「自動排序 import」：把 MyList.tsx 開頭兩行對調，其他一字不動。 */
const swap = { name: "swap", enforce: "pre" as const, transform(code: string, id: string) {
  if (!id.endsWith("MyList.tsx")) return null;
  const [a, b, ...rest] = code.split("\n");
  return [b, a, ...rest].join("\n");
} };
/** 把 layer 名單放在所有樣式之前。 */
const layers = { name: "layers", enforce: "pre" as const, transform: (code: string, id: string) => (id.endsWith("main.tsx") ? `import "./layers.css";\n${code}` : null) };
const NAMES: Record<string, string> = { "rgb(255, 0, 0)": "紅", "rgb(0, 0, 0)": "黑", "rgb(128, 128, 128)": "灰" };

const WAYS: [string, string, BuildOptions][] = [
  ["plain", "全域 class", {}],
  ["modules", "CSS Modules", { overlays: ["ch19/order-modules"] }],
  ["layers", "@layer", { overlays: ["ch19/order-layers"], plugins: [layers] }],
  ["both", "兩者一起用", { overlays: ["ch19/order-modules", "ch19/order-both"], plugins: [layers] }],
];
const got: Record<string, string> = {};
for (const [key, label, opts] of WAYS) {
  const cancel: string[] = [], notes: string[] = [];
  for (const sorted of [false, true]) {
    const built = await buildApp({ root: "ch19/order", ...opts, plugins: [...(opts.plugins ?? []), ...(sorted ? [swap] : [])] });
    try {
      const color = async (s: string, page: Parameters<Parameters<typeof stage>[1]>[0]["page"]) => NAMES[await page.locator(s).evaluate((el) => getComputedStyle(el).color)] ?? "？";
      const orders = sorted ? [["Help", "Alerts"]] : [["Help", "Alerts"], ["Alerts", "Help"]];
      await stage({ built, open: null }, async ({ browser, url }) => { for (const order of orders) {
        const page = await browser.newPage();
        await page.goto(url);
        await page.locator("#root > button:first-child").waitFor();
        if (order[0] === "Help") cancel.push(await color("#root > button:first-child", page));
        if (sorted) break;
        for (const n of order) { await page.getByRole("button", { name: `打開 ${n}` }).click(); await page.locator(`#${n.toLowerCase()}`).waitFor(); }
        await page.waitForTimeout(50);
        notes.push(`${await color("#help", page)}${await color("#alerts", page)}`);
      } });
      if (key === "modules" && !sorted) {
        const css = built.assets.filter((a) => a.name.endsWith(".css")).map((a) => fs.readFileSync(path.join(built.dir, a.name), "utf8").trim());
        console.log(`CSS Modules 打包後的內容：\n${css.map((c) => `  ${c}`).join("\n")}`);
      }
    } finally { built.cleanup(); }
  }
  got[key] = `${cancel.join("→")}｜${notes.join("、")}`;
  console.log(`${label}\n  取消按鈕：原本${cancel[0]}，對調匯入後${cancel[1]}\n  說明與通知的顏色：先開說明 ${notes[0]}，先開通知 ${notes[1]}`);
}
check("全域 class 兩種病都有", got.plain === "紅→黑｜紅紅、灰灰", got.plain);
check("CSS Modules 治撞名，不治順序", got.modules === "紅→黑｜灰紅、灰紅", got.modules);
check("@layer 治順序，不治撞名", got.layers!.startsWith("紅→紅｜") && !got.layers!.endsWith("灰紅、灰紅"), got.layers);
check("一起用，兩種都治好", got.both === "紅→紅｜灰紅、灰紅", got.both);
finish();
