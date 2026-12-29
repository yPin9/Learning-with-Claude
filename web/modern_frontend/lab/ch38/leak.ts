// 重複換日期，看記憶體會不會一直長；會的話，找出是誰抓著不放。
import type { CDPSession } from "@playwright/test";
import { buildApp } from "../tools/build.ts";
import { check, finish } from "../tools/check.ts";
import { stage } from "../tools/stage.ts";
import { NOW, spots } from "./versions.ts";

type Reading = { nodes: number; listeners: number; heap: number };
/** 先強迫回收，再讀數字。沒有回收的話，讀到的是「還沒清」，和「清不掉」分不出來。 */
async function read(cdp: CDPSession): Promise<Reading> {
  await cdp.send("HeapProfiler.collectGarbage");
  const m = new Map((await cdp.send("Performance.getMetrics")).metrics.map((x) => [x.name, x.value]));
  return { nodes: m.get("Nodes") ?? 0, listeners: m.get("JSEventListeners") ?? 0, heap: (m.get("JSHeapUsedSize") ?? 0) / 1e6 };
}
/** 目前記憶體裡還活著、但已經不在畫面上的元素。 */
async function detached(cdp: CDPSession): Promise<string[]> {
  const proto = await cdp.send("Runtime.evaluate", { expression: "HTMLElement.prototype" });
  const { objects } = await cdp.send("Runtime.queryObjects", { prototypeObjectId: proto.result.objectId! });
  // 結果裡也會有各種元素的 prototype，它們不是真的元素，讀 isConnected 會丟錯，先濾掉。
  const { result, exceptionDetails } = await cdp.send("Runtime.callFunctionOn", {
    objectId: objects.objectId!, returnByValue: true,
    functionDeclaration: "function () { return this.filter((e) => !Object.hasOwn(e, 'constructor') && !e.isConnected).map((e) => e.className || e.tagName.toLowerCase()); }",
  });
  if (exceptionDetails) throw new Error("查詢留在記憶體裡的元素時失敗");
  return result.value as string[]; // 上面那個函式回傳的就是字串陣列
}
/** window 上掛了哪些監聽器，各來自哪個函式。 */
async function onWindow(cdp: CDPSession): Promise<Map<string, number>> {
  const win = await cdp.send("Runtime.evaluate", { expression: "window" }), count = new Map<string, number>(), files = new Map<string, string[]>();
  for (const l of (await cdp.send("DOMDebugger.getEventListeners", { objectId: win.result.objectId! })).listeners) {
    const file = files.get(l.scriptId) ?? (await cdp.send("Debugger.getScriptSource", { scriptId: l.scriptId })).scriptSource.split("\n");
    files.set(l.scriptId, file);
    const line = file[l.lineNumber]?.trim() ?? "?";
    const key = `${l.type}｜${line}`;
    count.set(key, (count.get(key) ?? 0) + 1);
  }
  return count;
}
const grew: Record<string, Reading[]> = {}, left: Record<string, string[]> = {};
let guilty: [string, number][] = [];
for (const [name, overlays] of [["現況", NOW], ["多了一個小功能", [...NOW, "ch38/leak"]]] as const) {
  const built = await buildApp({ overlays: [...overlays], minify: false });
  try {
    await stage({ built, server: { seed: "large" } }, async ({ page }) => {
      await page.locator(".block").first().waitFor();
      const go = await spots(page), cdp = await page.context().newCDPSession(page);
      await cdp.send("Performance.enable");
      await cdp.send("Debugger.enable");
      const flip = async (times: number) => { for (let i = 0; i < times; i++) { const back = page.waitForResponse((r) => r.url().includes("/api/bookings")); await (i % 2 ? go.prev() : go.next()); await back; await page.waitForTimeout(25); } };
      await flip(6); // 暖身：第一輪會建立快取、編譯程式，本來就會長
      grew[name] = [await read(cdp)];
      for (let round = 0; round < 3; round++) { await flip(6); grew[name].push(await read(cdp)); }
      console.log(`${name}，每換 6 天讀一次\n  節點　　 ${grew[name].map((r) => r.nodes).join(" → ")}\n  監聽器　 ${grew[name].map((r) => r.listeners).join(" → ")}\n  堆積(MB) ${grew[name].map((r) => r.heap.toFixed(1)).join(" → ")}`);
      left[name] = await detached(cdp);
      console.log(`  不在畫面上卻還活著的元素 ${left[name].length} 個`);
      if (name !== "現況") guilty = [...await onWindow(cdp)].filter(([, n]) => n > 1).sort((a, b) => b[1] - a[1]); // 只有一個的多半是 Playwright 自己掛的
    });
  } finally { built.cleanup(); }
}
console.log(`window 上的監聽器\n${guilty.map(([k, n]) => `  ${n} 個 ${k}`).join("\n")}`);
const steps = (name: string) => grew[name]!.slice(1).map((r, i) => r.nodes - grew[name]![i]!.nodes);
check("現況：節點與監聽器完全沒有增加", steps("現況").every((n) => n === 0) && grew["現況"]!.every((r) => r.listeners === grew["現況"]![0]!.listeners) && left["現況"]!.length === 0);
check("有洩漏的版本：每一輪都增加，而且增加得一樣多", steps("多了一個小功能").every((n) => n > 500 && n === steps("多了一個小功能")[0]));
check("window 上的監聽器指得出是哪一行", guilty.length === 1 && guilty[0]![0].includes("setCut"));
finish();
