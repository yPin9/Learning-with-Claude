// Ch 32 共用：開頁面到指定狀態，以及四種檢查。每種檢查只回答自己看得到的那件事。
import { createRequire } from "node:module";
const AXE = createRequire(import.meta.url).resolve("axe-core/axe.min.js");
export const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]; // WCAG 2.2 的 A 與 AA（2.2 新增的 A 級，axe 沒有規則）

// 公告在開頁 1.2 秒後才出現。不等它，快照有時有這一行、有時沒有
const roomsReady = async (p) => { await p.waitForSelector("#list img"); await p.getByText("公告：").waitFor(); };

// 頁面 × 狀態。錯誤、取消後、找不到這些狀態，只開網址掃不到。
export const STATES = {
  "首頁": ["/"],
  "訂房": ["/book.html"],
  "訂房：空白送出": ["/book.html", (p) => p.press("#submit", "Enter")],
  "我的預約": ["/mine.html", (p) => p.waitForSelector("#rows tr")],
  "我的預約：取消後": ["/mine.html", async (p) => { await p.waitForSelector("#rows tr"); await p.locator("#rows tr").first().locator("button").last().press("Enter"); }],
  "會議室": ["/rooms.html", roomsReady],
  "會議室：找不到": ["/rooms.html", async (p) => { await roomsReady(p); await p.fill("#q", "視訊"); await p.waitForTimeout(700); }],
  "方案": ["/upgrade.html"],
};
export async function visit(page, url, name) {
  const [path, act] = STATES[name];
  await page.request.post(url + "/api/reset");
  await page.goto(url + path, { waitUntil: "networkidle" });
  await act?.(page);
}

// 1. axe：宣告過的東西合不合規則。target-size 預設關閉，要自己打開。
export async function axe(page) {
  await page.addScriptTag({ path: AXE });
  return page.evaluate(async (tags) => {
    const r = await window.axe.run(document, { runOnly: tags, rules: { "target-size": { enabled: true } } });
    return r.violations.map((v) => ({ id: v.id, n: v.nodes.length }));
  }, TAGS);
}

// 2. 樣子像控制項、鍵盤卻停不到的元素（做法同 ch29/scan.mjs），以及沒有 <label> 的欄位。
export const suspects = (page) => page.evaluate(() => {
  const hand = [...document.querySelectorAll("body *")].filter((e) => getComputedStyle(e).cursor === "pointer" && !e.closest("a, button, input, select, textarea, label, [tabindex]"));
  return { fake: hand.filter((e) => !hand.includes(e.parentElement)).length, nolabel: [...document.querySelectorAll("input, select, textarea")].filter((e) => !e.labels.length).length };
});

// 3. 無障礙樹：瀏覽器交給輔助科技的角色、名稱與狀態。
export const tree = (page) => page.locator("body").ariaSnapshot();

// 補充規則：標成有錯的欄位，要用 aria-describedby 接到一段看得到的文字。teeth.mjs 發現四種檢查都漏掉它，才加上的。
export const orphanErrors = (page) => page.evaluate(() => [...document.querySelectorAll('[aria-invalid="true"]')].filter((e) =>
  !(e.getAttribute("aria-describedby") ?? "").split(" ").some((i) => document.getElementById(i)?.matches(".err") && document.getElementById(i).textContent.trim())).map((e) => e.id));
