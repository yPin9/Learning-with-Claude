// 一套無害的「攻擊」：外來字串如果被當成程式執行，只會在 globalThis.ran 留下記號。全部打在本機自己的頁面上。
import type { Page } from "@playwright/test";
import type { Way } from "./src/ways.tsx";

const MARK = "(globalThis.top ?? globalThis).ran = [1]";
export const UPLOAD = "/uploads/notes.js"; // 假裝是別的使用者上傳的附件，和網站同一個來源
export const uploaded = `${MARK};`;
const IMG = `<img src=x onerror="${MARK}">`;
export const VALUES: Record<Way, string> = {
  text: IMG, attribute: `"><img src=x onerror="${MARK}">`, link: `javascript:void(${MARK})`, html: IMG,
  frame: `<script src="${UPLOAD}"></script>`, ref: IMG, goto: `javascript:void(${MARK})`, script: UPLOAD, evaluate: `${MARK}; return 1`,
};

/** 把字串用指定的寫法放進畫面，回傳它有沒有被執行。 */
export async function tryOne(page: Page, url: string, way: Way): Promise<boolean> {
  await page.goto(url);
  await page.waitForFunction(() => typeof globalThis.show === "function");
  await page.evaluate(([w, v]) => globalThis.show(w, v), [way, VALUES[way]] as const);
  if (way === "link" || way === "goto") await page.locator("#link").click();
  await page.waitForTimeout(150);
  return page.evaluate(() => globalThis.ran !== undefined);
}
