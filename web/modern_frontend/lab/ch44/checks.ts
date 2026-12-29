// 舊表單現在的行為，寫成八項檢查。先對舊版跑到全過，才開始動手；之後每一步都跑同一份。
import type { Page } from "@playwright/test";

/** 操作方式會變，行為不變。所以「怎麼選會議室」集中在這裡，檢查本身不碰結構。 */
async function pick(page: Page, name: string): Promise<void> {
  const select = page.locator("select");
  if (await select.count()) return void (await select.selectOption({ label: name }));
  await page.locator("#room").click();
  await page.locator("#room li", { hasText: name }).click();
}
const shown = (page: Page) => page.evaluate(() => {
  const s = document.querySelector("select");
  return s ? s.selectedOptions[0]!.textContent : document.querySelector("#room span")?.textContent;
});
const GOOD = { title: "週會", date: "2026/12/08", start: "10:00", end: "11:00", attendees: "4", dept: "R1", ext: "101", cost: "C1", purpose: "討論", note: "" };
async function fill(page: Page, room: string, change: Partial<typeof GOOD> = {}): Promise<void> {
  if (room) await pick(page, room);
  for (const [k, v] of Object.entries({ ...GOOD, ...change })) await page.fill(`[name=${k}]`, v);
}
const says = (page: Page, text: string) => page.waitForFunction((t) => document.querySelector("#msg")?.textContent === t, text, { timeout: 1500 }).then(() => true, () => false);
const empty = async (page: Page) => (await shown(page)) === "選擇空間" && (await page.locator("input").evaluateAll((all) => all.every((i) => (i as HTMLInputElement).value === "")));

export async function run(page: Page, url: string): Promise<Map<string, boolean>> {
  const out = new Map<string, boolean>(), errors: string[] = [], sent: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (r) => { if (r.method() === "POST" && r.url().endsWith("/api/bookings")) sent.push(r.postData() ?? ""); });
  const open = async () => { await fetch(`${url}/api/reset`, { method: "POST" }); await page.goto(`${url}/book.html`); await page.waitForSelector("#f"); await page.waitForSelector("#room, select"); };
  const same = (a: string, b: object) => JSON.stringify(Object.entries(JSON.parse(a || "{}") as object).toSorted()) === JSON.stringify(Object.entries(b).toSorted());

  await open(); await fill(page, "Taipei"); await page.click("#submit");
  out.set("訂得成，顯示「作業完成」", await says(page, "作業完成"));
  out.set("送出的內容和舊版相同", same(sent[0] ?? "", { ...GOOD, date: "2026-12-08", room: "taipei", owner: "alice" }));
  out.set("送出後清空", await empty(page));
  await page.goto(`${url}/mine.html`);
  out.set("另一頁看得到這筆預約", await page.getByText("2026-12-08").waitFor({ timeout: 1500 }).then(() => true, () => false));

  await open(); await fill(page, "Taipei", { date: "2026/12/03" }); await page.click("#submit");
  out.set("撞到別人，顯示 E-4090，也清空", (await says(page, "E-4090 作業失敗")) && (await empty(page)));

  await open(); sent.length = 0; await fill(page, "", {}); await page.click("#submit");
  out.set("沒選空間，不送出", (await says(page, "E-4012 驗證失敗")) && sent.length === 0);

  await open(); await fill(page, "Tokyo"); await page.click("#clear");
  out.set("按清除，看到的也清空", await empty(page));
  out.set("沒有未接住的錯誤", errors.length === 0);
  return out;
}
