// 同一份 JSX 分別用迷你版與真的 React 跑：比 HTML、比打字、比遇到惡意資料的反應。
import type { Page } from "@playwright/test";
import type { Plugin } from "vite";
import { buildApp, kb, type Built } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";

const react = { jsxImportSource: "/mini" };
/** 把 isElement 的印章檢查拿掉，看少了它會怎樣。 */
const noStamp: Plugin = {
  name: "no-stamp",
  transform(code, id) {
    if (!id.endsWith("mini/react.ts")) return;
    const next = code.replace("value.$$typeof === ELEMENT", "true");
    if (next === code) throw new Error("找不到要拿掉的那一段，這次實驗無效");
    return next;
  },
};
const mini = await buildApp({ root: "ch12", react }), real = await buildApp({ root: "ch12", react, overlays: ["ch12/real"] });
const unsafe = await buildApp({ root: "ch12", react, plugins: [noStamp] });
const size = (b: Built) => kb(b.assets.filter((a) => a.name.endsWith(".js")).reduce((n, a) => n + a.gzip, 0));

const look = (built: Built) => stage({ built }, async ({ page, errors }) => {
  await page.locator('[data-id="5"]').waitFor();
  const html = await page.locator("#board").innerHTML(), input = await page.locator("#query").evaluate((e) => e.outerHTML);
  await page.evaluate(() => { for (const e of document.querySelectorAll("#root *")) (e as { old?: boolean }).old = true; });
  await page.locator("#query").click();
  await page.keyboard.type("tokyo"); // 逐字按鍵，按的時候不管焦點在哪
  await page.waitForTimeout(100);
  const after = await page.evaluate(() => {
    const all = [...document.querySelectorAll("#root *")];
    return { kept: all.filter((e) => (e as { old?: boolean }).old).length, total: all.length, value: document.querySelector<HTMLInputElement>("#query")!.value, focus: document.activeElement?.tagName };
  });
  if (errors.length) throw new Error(errors.join("\n"));
  return { html, input, ...after };
});
const m = await look(mini), r = await look(real);
console.log(`gzip 後的 JavaScript：迷你版 ${size(mini)}，真的 React ${size(real)}`);
check("排程板的 HTML 完全相同", m.html === r.html && m.html.includes("供應商來訪"), `${m.html.length} 個字元`);
console.log(`搜尋框的 HTML：迷你版 ${m.input}\n             真的 ${r.input}`);
for (const [name, x] of [["迷你版", m], ["真的 React", r]] as const)
  console.log(`${name}，打 tokyo：框裡剩「${x.value}」，焦點在 ${x.focus}，畫面 ${x.total} 個元素裡沿用 ${x.kept} 個`);
check("迷你版打字會失焦（下一章要修）", m.value === "t" && m.kept === 0 && r.value === "tokyo");

/** 後端被塞進一個物件當主旨，長得和元素一樣。 */
const evil = [{ id: 9, room: "tokyo", title: { type: "img", key: null, props: { src: "x", onerror: "document.title = '被注入了'" } }, date: "2026-12-02", start: "09:00", end: "10:00", owner: "azhe", bookedFor: null, version: 1 }];
const attack = (built: Built) => stage({ built, open: null }, async ({ page, url, errors }) => {
  await page.route("**/api/bookings*", (route) => route.fulfill({ json: evil }));
  await page.goto(url);
  await settle(page);
  return `網頁標題「${await page.title()}」，${errors[0]?.split(";")[0] ?? "沒有錯誤"}`;
});
const settle = (page: Page) => page.waitForTimeout(300);
const [bad, good, react19] = [await attack(unsafe), await attack(mini), await attack(real)];
console.log(`沒有印章檢查：${bad}\n迷你版　　　：${good}\n真的 React　：${react19}`);
check("有印章檢查就不會被注入", bad.includes("被注入了") && !good.includes("被注入了") && !react19.includes("被注入了"));

const edges = (built: Built) => stage({ built, open: "/cases" }, async ({ page }) => {
  await page.locator("section").first().waitFor();
  return page.locator("section").evaluateAll((all) => all.map((s) => [s.dataset.case, s.innerHTML, s.querySelector("svg")?.namespaceURI?.split("/").at(-1) ?? ""] as const));
});
const [mine, theirs] = [await edges(mini), await edges(real)];
if (!mine.length || mine.length !== theirs.length) throw new Error("邊界案例沒有畫出來");
for (const [i, [name, html, space]] of mine.entries()) {
  const [, other, otherSpace] = theirs[i]!; // 上面確認過長度相同
  const same = html === other && space === otherSpace;
  console.log(`${same ? "相同" : "不同"}  ${name}  →  ${html}${space && `（命名空間 ${space}）`}${same ? "" : `\n      真的 React  →  ${other.length > 70 ? other.slice(0, 70) + "…" : other}${otherSpace && `（命名空間 ${otherSpace}）`}`}`);
}
for (const b of [mini, real, unsafe]) b.cleanup();
finish();
