// 把 trace() 錄到的事件整理成「哪一種工作花了多少」。事件是巢狀的：點擊裡面有函式，函式裡面可能有版面計算。
// 直接把長度加起來會重複計算，所以每個事件只算自己的份，扣掉被它包住的事件。
import type { Span } from "../tools/trace.ts";

export const KINDS = ["程式", "樣式", "版面", "繪製", "回收"] as const;
export type Kind = (typeof KINDS)[number];
export type Cost = Record<Kind, number>;

const PAINT = new Set(["PrePaint", "Paint", "Layerize", "Commit", "UpdateLayer"]);
function kindOf(name: string): Kind | undefined {
  if (/^(MinorGC|MajorGC|V8\.GC_)/.test(name)) return "回收";
  if (name === "UpdateLayoutTree" || name === "ParseAuthorStyleSheet") return "樣式";
  if (name === "Layout") return "版面";
  if (PAINT.has(name)) return "繪製";
  if (/^(EventDispatch|FunctionCall|RunMicrotasks|EvaluateScript|TimerFire|FireAnimationFrame|FireIdleCallback|XHR|v8\.|V8\.)/.test(name)) return "程式";
  return undefined; // RunTask 之類的外殼，不屬於任何一種
}
export function breakdown(spans: Span[]): Cost {
  const cost: Cost = { 程式: 0, 樣式: 0, 版面: 0, 繪製: 0, 回收: 0 };
  const open: { end: number; kind: Kind | undefined }[] = []; // 目前打開的事件，由外到內
  for (const s of spans.toSorted((a, b) => a.ts - b.ts || b.dur - a.dur)) {
    if (!s.dur) continue;
    while (open.length && open.at(-1)!.end <= s.ts) open.pop();
    const outer = open.at(-1)?.kind, kind = kindOf(s.name) ?? outer; // 不認得的小事件算在外面那一層頭上
    if (kind) cost[kind] += s.dur;
    if (outer) cost[outer] -= s.dur;
    open.push({ end: s.ts + s.dur, kind });
  }
  if (cost.程式 + cost.版面 + cost.繪製 <= 0) throw new Error("沒有認得的事件，量測無效");
  return cost;
}
export const total = (c: Cost) => KINDS.reduce((n, k) => n + c[k], 0);
export const median = (xs: number[]) => xs.toSorted((a, b) => a - b)[Math.floor(xs.length / 2)]!;
