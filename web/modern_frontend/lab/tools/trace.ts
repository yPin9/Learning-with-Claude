// 用 Chrome DevTools Protocol 錄主執行緒的事件，整理成好讀的階段。只有 Chromium 能用。
import type { Page } from "@playwright/test";

export type Span = { name: string; ts: number; dur: number; args?: Record<string, unknown> };
/** 執行 action 期間，主執行緒上發生的事（毫秒，從錄影開始算）。 */
export async function trace(page: Page, action: () => Promise<unknown>): Promise<Span[]> {
  const cdp = await page.context().newCDPSession(page);
  const raw: { name: string; ts: number; dur?: number; tid: number; pid: number; ph: string; args?: Record<string, unknown> }[] = [];
  cdp.on("Tracing.dataCollected", (e) => raw.push(...(e.value as unknown as typeof raw)));
  await cdp.send("Tracing.start", { transferMode: "ReportEvents", traceConfig: { includedCategories: ["devtools.timeline", "blink.user_timing", "v8.execute"] } });
  try { await action(); } finally {
    const done = new Promise((r) => cdp.once("Tracing.tracingComplete", r));
    await cdp.send("Tracing.end");
    await done;
    await cdp.detach();
  }
  // 含有版面計算最多的那條執行緒就是這一頁的主執行緒。
  const count = new Map<string, number>();
  for (const e of raw) if (e.name === "UpdateLayoutTree" || e.name === "Layout" || e.name === "Paint") count.set(`${e.pid}/${e.tid}`, (count.get(`${e.pid}/${e.tid}`) ?? 0) + 1);
  const main = [...count].sort((a, b) => b[1] - a[1])[0]?.[0];
  if (!main) throw new Error("錄到的內容沒有任何版面或繪製事件，這次量測無效");
  const mine = raw.filter((e) => `${e.pid}/${e.tid}` === main && (e.ph === "X" || e.ph === "I" || e.ph === "R"));
  const t0 = Math.min(...mine.map((e) => e.ts));
  return mine.map((e) => ({ name: e.name, ts: (e.ts - t0) / 1000, dur: (e.dur ?? 0) / 1000, ...(e.args ? { args: e.args } : {}) })).sort((a, b) => a.ts - b.ts);
}
