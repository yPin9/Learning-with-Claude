// 量測用：數某個元件被呼叫幾次。這是在 render 裡做副作用，只有量測腳本先放好 __probe 才會動作。
declare global {
  var __probe: Record<string, number> | undefined;
}
export function probe(name: string): void {
  const p = globalThis.__probe;
  if (p) p[name] = (p[name] ?? 0) + 1;
}
