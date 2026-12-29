declare global {
  var __n: Record<string, number>;
  var __log: string[];
}
globalThis.__n = {};
globalThis.__log = [];
/** 量測用：在渲染裡計數是副作用，正式程式不要這樣寫。 */
export const count = (name: string) => { globalThis.__n[name] = (globalThis.__n[name] ?? 0) + 1; };
export const note = (text: string) => { if (globalThis.__log.at(-1) !== text) globalThis.__log.push(text); };
/** 故意燒掉幾毫秒，扮演一個很貴的元件。 */
export function burn(ms: number) {
  const end = performance.now() + ms;
  while (performance.now() < end);
}
