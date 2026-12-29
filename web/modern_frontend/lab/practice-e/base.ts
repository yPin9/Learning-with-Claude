// 為什麼起點不是原封不動的 answers/fixed；以及兩份解答的首頁有多大。
import { buildApp, kb } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { rootOf } from "./board.ts";

const seen: Record<string, { again: string; broken: string; date: string }> = {};
let status = 0, stored = "";
for (const [name, overlays] of [["answers/fixed", ["answers/fixed"]], ["＋ch21＋ch27", ["answers/fixed", "ch21/app", "ch27/app"]]] as const) {
  await stage({ overlays: [...overlays] }, async ({ page, url }) => {
    const send = async () => { await page.locator("#submit").click(); await page.waitForFunction(() => document.querySelector("#submit")?.textContent === "送出"); await page.waitForTimeout(100); };
    const said = async () => (await page.locator("form .error, #message").allInnerTexts()).join("").trim();
    const fill = async (start: string) => { await page.locator(`[data-room="seoul"] [data-start="${start}"]`).click(); await page.locator("#title").fill("面談"); };
    await page.locator(".block").first().waitFor();
    let lost = 0;
    await page.route("**/api/bookings", async (r) => { if (r.request().method() !== "POST" || lost++) return r.continue(); await r.fetch(); await r.abort(); }); // 後端做完了，回應弄丟
    await fill("16:00"); await send(); await send();
    if (lost !== 2) throw new Error(`應該送出 2 次，實際 ${lost} 次`);
    const again = await said();
    await page.unroute("**/api/bookings");
    await page.route("**/api/bookings", (r) => r.request().method() === "POST" ? r.fulfill({ status: 503, json: { code: "E-5000" } }) : r.continue());
    await fill("18:00"); await send();
    const broken = await said();
    await page.goto(`${url}/?date=2027-02-30`);
    seen[name] = { again, broken, date: (await page.locator("#date").getAttribute("data-date")) ?? "" };
    console.log(`== ${name}\n回應弄丟，再按一次送出：「${again}」\n後端回 503：「${broken}」\n網址寫 2027-02-30：畫面停在 ${seen[name].date}`);
    const res = await page.request.post(`${url}/api/bookings`, { data: { room: "seoul", title: "不存在的日子", date: "2027-02-30", start: "10:00", end: "11:00" } });
    status = res.status(); stored = ((await res.json()) as { date: string }).date; // 下面會檢查真的是 201
  });
}
console.log(`== 後端\n直接對 API 訂 2027-02-30：${status}，存成 ${stored}`);
const size = async (root: string) => { const b = await buildApp({ root }); b.cleanup(); return b.assets.filter((a) => a.name.endsWith(".js") && !a.name.includes("report")).reduce((n, a) => n + a.gzip, 0); };
const sizes: Record<string, number> = {};
for (const name of ["starter", "solution", "alt"]) { const { root, cleanup } = rootOf(`practice-e/${name}`); sizes[name] = await size(root); cleanup(); }
console.log(`== 首頁 JavaScript（gzip）\n起點 ${kb(sizes.starter!)}、solution ${kb(sizes.solution!)}、alt ${kb(sizes.alt!)}`); // 上面三個都量過
check("只疊 answers/fixed 時，兩種情況都說錯話", seen["answers/fixed"]!.again.includes("已經有人訂了") && seen["answers/fixed"]!.broken.includes("請檢查"));
check("疊上之後，重送會說訂好了，不存在的日子回到今天", seen["＋ch21＋ch27"]!.again.includes("訂好了") && seen["＋ch21＋ch27"]!.date === "2026-12-02");
check("後端的缺口還在，這個練習不修它", status === 201 && stored === "2027-02-30");
finish();
