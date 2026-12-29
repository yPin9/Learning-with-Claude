// 主執行緒卡住 600 毫秒，哪些動畫還在走？不問頁面（它卡住了），看瀏覽器真的輸出了哪些畫面。
import type { Page } from "@playwright/test";
import { check, finish } from "../tools/check.ts";
import { serve } from "../ch02/serve.ts";

const WAYS = ["CSS 動畫改 left", "JavaScript 每格改 transform", "CSS 動畫改 transform", "element.animate() 改 transform", "CSS 動畫同時改 transform 與 width"];
const html = `<!doctype html><meta charset="utf-8"><title>t</title><style>
  body { margin: 0; background: #fff; }
  i { position: absolute; left: 0; width: 20px; height: 20px; background: #000; }
  ${WAYS.map((_, n) => `i:nth-of-type(${n + 1}) { top: ${n * 40 + 10}px }`).join("\n")}
  .go .left { animation: left 2s linear both; }
  .go .move { animation: move 2s linear both; }
  .go .both { animation: both 2s linear both; }
  @keyframes both { to { transform: translateX(800px); width: 21px } }
  @keyframes left { to { left: 800px } }
  @keyframes move { to { transform: translateX(800px) } }
</style><i class="left"></i><i class="js"></i><i class="move"></i><i class="waapi"></i><i class="both"></i>`;

/** 錄下瀏覽器輸出的每一格，附上時間（毫秒）。 */
async function record(page: Page, action: () => Promise<unknown>): Promise<{ at: number; png: string }[]> {
  const cdp = await page.context().newCDPSession(page), frames: { at: number; png: string }[] = [];
  cdp.on("Page.screencastFrame", (f) => {
    frames.push({ at: (f.metadata.timestamp ?? 0) * 1000, png: f.data });
    void cdp.send("Page.screencastFrameAck", { sessionId: f.sessionId });
  });
  await cdp.send("Page.startScreencast", { format: "png", everyNthFrame: 1 });
  await action();
  await cdp.send("Page.stopScreencast");
  return frames;
}

await serve({ "index.html": html }, async (browser, url) => {
  const page = await browser.newPage({ viewport: { width: 900, height: 220 } });
  await page.goto(url);
  let jam = { from: 0, to: 0 };
  const frames = await record(page, async () => {
    jam = await page.evaluate(async () => {
      const js = document.querySelector<HTMLElement>(".js")!, t0 = performance.now();
      const step = () => { const p = Math.min((performance.now() - t0) / 2000, 1); js.style.transform = `translateX(${p * 800}px)`; if (p < 1) requestAnimationFrame(step); };
      document.body.className = "go";
      document.querySelector(".waapi")!.animate({ transform: ["none", "translateX(800px)"] }, { duration: 2000, fill: "both" });
      step();
      await new Promise((r) => setTimeout(r, 600));
      const from = Date.now();
      while (Date.now() - from < 600); // 模擬一段很長的計算
      return { from, to: Date.now() };
    });
    await page.waitForTimeout(300);
  });
  const during = frames.filter((f) => f.at > jam.from + 60 && f.at < jam.to - 20);
  // 換一個空白分頁解碼 PNG，找每一列第一個黑點在哪裡。
  const other = await browser.newPage();
  const spots = await other.evaluate(async ([pngs, rows]) => {
    const out: number[][] = [];
    for (const png of pngs) {
      const img = await createImageBitmap(await (await fetch(`data:image/png;base64,${png}`)).blob());
      const g = new OffscreenCanvas(img.width, img.height).getContext("2d")!;
      g.drawImage(img, 0, 0);
      out.push(Array.from({ length: rows }, (_, n) => { const d = g.getImageData(0, n * 40 + 20, img.width, 1).data; for (let x = 0; x < img.width; x++) if (d[x * 4]! < 128) return x; return -1; }));
    }
    return out;
  }, [during.map((f) => f.png), WAYS.length] as const);
  if (spots.length < 5) throw new Error(`卡住期間只錄到 ${spots.length} 格，無法判斷`);
  if (spots.flat().includes(-1)) throw new Error("有一格找不到方塊");
  const moved = WAYS.map((_, n) => Math.max(...spots.map((s) => s[n]!)) - Math.min(...spots.map((s) => s[n]!)));
  WAYS.forEach((name, n) => console.log(`${moved[n]! > 100 ? "照常移動" : moved[n]! === 0 ? "停住    " : `動了 ${moved[n]}`}  ${name}`));
  check("只有交給合成執行緒的兩種沒有停", moved[0] === 0 && moved[1] === 0 && moved[2]! > 100 && moved[3]! > 100 && moved[4] === 0);
});
finish();
