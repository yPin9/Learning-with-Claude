// 同一頁的四種送法，在慢網路下各個里程碑出現的時間。
import { buildApp, loadServer } from "../tools/build.ts";
import { stage } from "../tools/stage.ts";
import { handler, type Mode, type ServerModule } from "./ssr.ts";

// 在頁面程式之前執行：每次 DOM 有變就檢查里程碑到了沒。
const WATCH = `
  globalThis.__t = {};
  const seen = (k, ok) => { if (ok && !(k in __t)) __t[k] = Math.round(performance.now()); };
  new MutationObserver(() => {
    const has = (s) => { const e = document.querySelector(s); return e && !e.closest("[hidden]"); };
    seen("rooms", has("#rooms li"));
    seen("usage", has("#usage li"));
    seen("ready", document.documentElement?.dataset.ready === "yes");
  }).observe(document, { childList: true, subtree: true, attributes: true });
`;
const server = await loadServer<ServerModule>("src/server.tsx", { root: "ch31" });
const ssr = await buildApp({ root: "ch31" }), csr = await buildApp({ root: "ch31", overlays: ["ch31/csr"] });
const NAMES: Record<Mode, string> = { csr: "CSR", ssr: "SSR，全部等齊", stream: "串流", late: "串流，腳本寫在 head" };
console.log("｜第一個位元組｜看得到會議室｜看得到使用率｜能操作");
const got: Record<string, Record<string, number>> = {};
for (const mode of ["csr", "ssr", "stream", "late"] as const) {
  const built = mode === "csr" ? csr : ssr;
  await stage({ built, server: { handler: handler(mode, built, server) }, open: null, init: WATCH }, async ({ page, url, errors }) => {
    const cdp = await page.context().newCDPSession(page);
    await cdp.send("Network.enable");
    await cdp.send("Network.emulateNetworkConditions", { offline: false, latency: 150, downloadThroughput: 200_000, uploadThroughput: 100_000 });
    await page.goto(url, { waitUntil: "commit" });
    await page.waitForFunction(() => Object.keys((globalThis as unknown as { __t: object }).__t).length === 3);
    const t = await page.evaluate(() => ({ ...(globalThis as unknown as { __t: Record<string, number> }).__t, ttfb: Math.round((performance.getEntriesByType("navigation")[0] as PerformanceNavigationTiming).responseStart) })) as Record<string, number>;
    if (errors.length) throw new Error(errors.join("\n"));
    t.ready = Math.max(t.ready!, t.rooms!); // 還沒有東西可以操作時，程式就緒不算能操作
    got[mode] = t;
    const s = (k: string) => `${(t[k]! / 1000).toFixed(1)} 秒`;
    console.log([NAMES[mode], s("ttfb"), s("rooms"), s("usage"), s("ready")].join("｜"));
  });
}
console.log(`JavaScript（未壓縮）${(ssr.assets.find((a) => a.name.endsWith(".js"))!.bytes / 1000).toFixed(0)} kB`);
ssr.cleanup(); csr.cleanup();
const ok = got.stream!.rooms! < got.ssr!.rooms! && got.stream!.ready! < got.late!.ready! && got.csr!.rooms! > got.stream!.rooms!;
if (!ok) { console.log("順序和正文寫的不同"); process.exitCode = 1; }
