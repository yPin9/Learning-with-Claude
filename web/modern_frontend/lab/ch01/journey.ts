// 錄下按一次「後一天」：從滑鼠放開，到新一天的預約出現在螢幕上。後端延遲固定 120 毫秒，方便辨認。
import { stage } from "../tools/stage.ts";
import { trace, type Span } from "../tools/trace.ts";

await stage({ server: { latency: 120 } }, async ({ page }) => {
  await page.locator('[data-id="5"]').first().waitFor();
  await page.waitForTimeout(300);
  const spans = await trace(page, async () => {
    await page.getByRole("button", { name: "後一天" }).click();
    await page.locator('[data-id="1"]').first().waitFor();
    await page.waitForTimeout(100);
  });
  const type = (e: Span) => (e.args?.data as { type?: string } | undefined)?.type;
  const url = (e: Span) => (e.args?.data as { url?: string } | undefined)?.url ?? "";
  const click = spans.find((e) => e.name === "EventDispatch" && type(e) === "click");
  const send = spans.find((e) => e.name === "ResourceSendRequest" && url(e).includes("/api/bookings"));
  if (!click || !send) throw new Error("沒有錄到 click 或請求，量測無效");
  const id = (e: Span) => (e.args?.data as { requestId?: string } | undefined)?.requestId;
  const got = spans.find((e) => e.name === "ResourceFinish" && id(e) === id(send));
  if (!got) throw new Error("沒有錄到回應，量測無效");
  const after = (t: number, name: string) => spans.find((e) => e.name === name && e.ts >= t);
  const paint1 = after(click.ts + click.dur, "Paint"), paint2 = after(got.ts, "Paint");
  const at = (t: number) => `${(t - click.ts).toFixed(0).padStart(4)} ms`;
  console.log(`${at(click.ts)}  click 事件送到 React，處理完共 ${click.dur.toFixed(1)} ms`);
  console.log(`${at(send.ts)}  送出 GET ${new URL(url(send)).pathname}${new URL(url(send)).search}`);
  if (paint1) console.log(`${at(paint1.ts)}  第一次繪製：日期已經換了，格子還是前一天的預約`);
  console.log(`${at(got.ts)}  回應收完`);
  if (paint2) console.log(`${at(paint2.ts)}  第二次繪製：新一天的預約出現`);
  const work = spans.filter((e) => ["EventDispatch", "FunctionCall", "RunMicrotasks", "UpdateLayoutTree", "Layout", "PrePaint", "Paint", "Layerize"].includes(e.name) && e.ts >= click.ts && e.ts <= (paint2?.ts ?? 0));
  // 事件會互相包含，合併重疊的區段才不會重複計算。
  let busy = 0, end = -1;
  for (const e of work) { const from = Math.max(e.ts, end), to = e.ts + e.dur; if (to > from) { busy += to - from; end = to; } }
  const total = (paint2?.ts ?? 0) - click.ts;
  console.log(`全程 ${total.toFixed(0)} ms，主執行緒真正在忙的約 ${busy.toFixed(0)} ms，其餘在等`);
});
