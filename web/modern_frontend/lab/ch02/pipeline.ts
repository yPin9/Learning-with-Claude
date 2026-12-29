// 連續 30 個畫面，每次改一個屬性，數主執行緒各階段錄到幾筆事件。
import { trace, type Span } from "../tools/trace.ts";
import { serve } from "./serve.ts";

const html = `<!doctype html><meta charset="utf-8"><title>t</title>
<style>
  #box { position: absolute; left: 0; top: 40px; width: 80px; height: 24px; background: teal; }
  .layer { will-change: transform, opacity; }
  @keyframes slide { to { transform: translateX(300px); } }
  .slide { animation: slide 500ms linear; }
</style>
<div id="box"></div>${"<p>專案週報</p>".repeat(50)}`;

type Step = (box: HTMLElement, i: number) => void;
const CASES: [string, string, Step][] = [
  ["left", "", (b, i) => { b.style.left = `${i * 10}px`; }],
  ["width", "", (b, i) => { b.style.width = `${80 + i}px`; }],
  ["background-color", "", (b, i) => { b.style.backgroundColor = `rgb(0 ${i * 8} 128)`; }],
  ["transform", "", (b, i) => { b.style.transform = `translateX(${i * 10}px)`; }],
  ["transform（獨立圖層）", "layer", (b, i) => { b.style.transform = `translateX(${i * 10}px)`; }],
  ["opacity（獨立圖層）", "layer", (b, i) => { b.style.opacity = String(1 - i / 40); }],
];
const count = (spans: Span[], name: string) => String(spans.filter((s) => s.name === name).length).padStart(5);
const row = (name: string, spans: Span[]) => console.log(`${count(spans, "UpdateLayoutTree")} ${count(spans, "Layout")} ${count(spans, "Paint")}   ${name}`);

await serve({ "index.html": html }, async (browser, url) => {
  console.log(" 樣式  版面  繪製   改什麼（30 個畫面）");
  for (const [name, cls, step] of CASES) {
    const p = await browser.newPage();
    await p.goto(url);
    await p.evaluate((c) => { document.querySelector("#box")!.className = c; }, cls);
    await p.waitForTimeout(150);
    row(name, await trace(p, () => p.evaluate(`(async () => {
      const step = ${step.toString()}, box = document.querySelector("#box");
      for (let i = 1; i <= 30; i++) await new Promise((r) => requestAnimationFrame(() => { step(box, i); r(); }));
      await new Promise((r) => requestAnimationFrame(() => setTimeout(r)));
    })()`)));
    await p.close();
  }
  const p = await browser.newPage();
  await p.goto(url);
  await p.waitForTimeout(150);
  row("transform（CSS 動畫，約 30 個畫面）", await trace(p, () => p.evaluate(() => new Promise<void>((r) => {
    const box = document.querySelector("#box")!;
    box.addEventListener("animationend", () => r());
    box.className = "slide";
  }))));
});
