// 示範：課程已經替 13 個問題寫好重現，這裡直接引用。你的稽核要自己寫，形狀看 contract.ts。
import type { Evidence } from "../contract.ts";
import { KNOWN } from "../scenes.ts";

const pick = (id: string): Evidence => KNOWN[id]!; // 13 個編號都在
export const EVIDENCE: Record<string, Evidence> = {
  A01: pick("FE-01"), A02: pick("FE-06"), A03: pick("FE-05"), A04: pick("FE-08"), A05: pick("FE-09"), A06: pick("FE-13"), A07: pick("FE-11"),
  A08: pick("FE-03"), A09: pick("FE-12"), A10: pick("FE-07"), A11: pick("FE-04"), A12: pick("FE-10"), A13: pick("FE-02"),
  // 13 條之外，自己找到的兩條
  A14: {
    title: "讀不到會議室時，板子是空白的，沒有說明",
    opts: { open: null },
    async run({ page, url }) {
      await page.route("**/api/rooms", (r) => r.fulfill({ status: 503, json: { code: "E-5000" } }));
      const asked = page.waitForResponse("**/api/rooms");
      await page.goto(url); await asked;
      const said = await page.getByText(/讀不到|無法/).first().waitFor({ timeout: 1500 }).then(() => true, () => false);
      return { bad: !said, detail: said ? "有說明" : "沒有任何說明" };
    },
  },  A15: {
    title: "預約右邊的格子整排往右擠，按到的時間和看到的不同",
    async run({ page }) {
      await page.locator('[data-id="6"]').first().waitFor();
      const left = async (room: string) => (await page.locator(`[data-room="${room}"] [data-start="18:00"]`).first().boundingBox())?.x ?? 0; // Seoul 這天沒有預約，拿來當尺
      const taipei = await left("taipei"), seoul = await left("seoul");
      return { bad: Math.abs(taipei - seoul) > 5, detail: `18:00 的格子，Taipei 和 Seoul 差 ${Math.round(Math.abs(taipei - seoul))} px` };
    },
  },
};
